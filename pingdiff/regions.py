"""Server location list, for players in every region.

PingDiff builds its list only from the official IP lists and geofeeds of the cloud and game
server providers that Call of Duty uses: Google Cloud, Microsoft Azure, Vultr, Amazon Web
Services (AWS EC2), Oracle Cloud (OCI), i3D.net, DigitalOcean and Linode (Akamai). Each
provider region is assigned to a city below, so every region is covered and "Block all"
doesn't leak.
"""

from __future__ import annotations

import csv
import ipaddress
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import re

GCP_URL = "https://www.gstatic.com/ipranges/cloud.json"
VULTR_URL = "https://geofeed.constant.com/?json"
# Microsoft publishes the Azure list each week under a new file name (the date).
AZURE_URL = "https://download.microsoft.com/download/7/1/D/71D86715-5596-4529-9B13-DA13A5DE5B63/ServiceTags_Public_{date}.json"
AWS_URL = "https://ip-ranges.amazonaws.com/ip-ranges.json"
OCI_URL = "https://docs.oracle.com/en-us/iaas/tools/public_ip_ranges.json"
I3D_GEO_URL = "https://stat.ripe.net/data/maxmind-geo-lite-announced-by-as/data.json?resource=AS49544"
I3D_ANN_URL = "https://stat.ripe.net/data/announced-prefixes/data.json?resource=AS49544"
DO_URL = "https://digitalocean.com/geo/google.csv"
LINODE_URL = "https://geoip.linode.com/"
DEMONWARE_URL = "https://stat.ripe.net/data/announced-prefixes/data.json?resource=AS60229"
ZFF2_URL = "https://raw.githubusercontent.com/zFF2/cod-server-list/main/cod_servers_all.json"
GEOMATE_URL = "https://raw.githubusercontent.com/hudra0/geomate/main/files/etc/geomate.d/cod_servers.txt"

REGIONS = [
    ('us-east', 'US East'),
    ('us-central', 'US Central'),
    ('us-west', 'US West'),
    ('south-america', 'South America'),
    ('eu-west', 'Europe West'),
    ('eu-central', 'Europe Central'),
    ('eu-north', 'Europe North'),
    ('middle-east', 'Middle East'),
    ('africa', 'Africa'),
    ('asia', 'Asia'),
    ('oceania', 'Oceania'),
    ('other', 'Other'),
]

# Location id -> (region id, name, country)
LOCATIONS = {
    # Other
    'new-regions': ('other', 'New provider regions', ''),
    'cod-community': ('other', 'Community CoD servers (other hosts)', ''),
    'cod-community-seed': ('other', 'Community snapshot candidates (unverified)', ''),
    # US East
    'us-virginia': ('us-east', 'Virginia', 'US'),
    'us-new-jersey': ('us-east', 'New Jersey', 'US'),
    'us-ohio': ('us-east', 'Ohio', 'US'),
    'us-atlanta': ('us-east', 'Atlanta', 'US'),
    'us-miami': ('us-east', 'Miami', 'US'),
    'ca-quebec': ('us-east', 'Quebec City', 'CA'),
    'ca-montreal': ('us-east', 'Montreal', 'CA'),
    'us-south-carolina': ('us-east', 'South Carolina', 'US'),
    'us-east7': ('us-east', 'US East (us-east7)', 'US'),
    'us-gov-east': ('us-east', 'US Gov East', 'US'),
    # US Central
    'us-chicago': ('us-central', 'Chicago', 'US'),
    'us-iowa': ('us-central', 'Iowa', 'US'),
    'us-st-louis': ('us-central', 'St. Louis', 'US'),
    'us-dallas': ('us-central', 'Dallas', 'US'),
    'ca-toronto': ('us-central', 'Toronto', 'CA'),
    'us-azure-other': ('us-central', 'US (other Azure regions)', 'US'),
    'mx-queretaro': ('us-central', 'Queretaro', 'MX'),
    'us-san-antonio': ('us-central', 'San Antonio', 'US'),
    'us-central2': ('us-central', 'US Central (us-central2)', 'US'),
    'us-minneapolis': ('us-central', 'Minneapolis', 'US'),
    'us-kansas-city': ('us-central', 'Kansas City', 'US'),
    'us-houston': ('us-central', 'Houston', 'US'),
    'us-memphis': ('us-central', 'Memphis', 'US'),
    'mx-monterrey': ('us-central', 'Monterrey', 'MX'),
    # US West
    'us-seattle': ('us-west', 'Washington State', 'US'),
    'us-bay-area': ('us-west', 'San Francisco Bay Area', 'US'),
    'us-los-angeles': ('us-west', 'Los Angeles', 'US'),
    'us-phoenix': ('us-west', 'Phoenix', 'US'),
    'us-salt-lake-city': ('us-west', 'Salt Lake City', 'US'),
    'us-wyoming': ('us-west', 'Wyoming', 'US'),
    'us-oregon': ('us-west', 'Oregon', 'US'),
    'us-las-vegas': ('us-west', 'Las Vegas', 'US'),
    'us-west8': ('us-west', 'US West (us-west8)', 'US'),
    'us-honolulu': ('us-west', 'Honolulu', 'US'),
    'ca-calgary': ('us-west', 'Calgary', 'CA'),
    'us-denver': ('us-west', 'Denver', 'US'),
    'us-gov-west': ('us-west', 'US Gov West', 'US'),
    # South America
    'br-sao-paulo': ('south-america', 'Sao Paulo', 'BR'),
    'cl-santiago': ('south-america', 'Santiago', 'CL'),
    'br-northeast': ('south-america', 'Brazil Northeast', 'BR'),
    'br-rio': ('south-america', 'Rio de Janeiro', 'BR'),
    'co-bogota': ('south-america', 'Bogota', 'CO'),
    'ar-buenos-aires': ('south-america', 'Buenos Aires', 'AR'),
    # Europe West
    'gb-london': ('eu-west', 'London', 'GB'),
    'fr-paris': ('eu-west', 'Paris', 'FR'),
    'be-belgium': ('eu-west', 'Belgium', 'BE'),
    'nl-amsterdam': ('eu-west', 'Amsterdam', 'NL'),
    'es-madrid': ('eu-west', 'Madrid', 'ES'),
    'ie-ireland': ('eu-west', 'Ireland', 'IE'),
    'fr-marseille': ('eu-west', 'Marseille', 'FR'),
    'gb-cardiff': ('eu-west', 'Cardiff', 'GB'),
    'gb-manchester': ('eu-west', 'Manchester', 'GB'),
    # Europe Central
    'de-frankfurt': ('eu-central', 'Frankfurt', 'DE'),
    'ch-zurich': ('eu-central', 'Zurich', 'CH'),
    'it-milan': ('eu-central', 'Milan', 'IT'),
    'pl-warsaw': ('eu-central', 'Warsaw', 'PL'),
    'at-vienna': ('eu-central', 'Vienna', 'AT'),
    'de-berlin': ('eu-central', 'Berlin', 'DE'),
    'ch-geneva': ('eu-central', 'Geneva', 'CH'),
    'it-turin': ('eu-central', 'Turin', 'IT'),
    'eu-west15': ('eu-central', 'Europe (europe-west15)', 'EU'),
    'de-hamburg': ('eu-central', 'Hamburg', 'DE'),
    'rs-belgrade': ('eu-central', 'Belgrade', 'RS'),
    'bg-sofia': ('eu-central', 'Sofia', 'BG'),
    'ro-bucharest': ('eu-central', 'Bucharest', 'RO'),
    'ua-kyiv': ('eu-central', 'Kyiv', 'UA'),
    # Europe North
    'fi-finland': ('eu-north', 'Finland', 'FI'),
    'se-sweden': ('eu-north', 'Sweden', 'SE'),
    'dk-copenhagen': ('eu-north', 'Copenhagen', 'DK'),
    'no-oslo': ('eu-north', 'Oslo', 'NO'),
    'no-stavanger': ('eu-north', 'Stavanger', 'NO'),
    # Middle East
    'qa-doha': ('middle-east', 'Doha', 'QA'),
    'sa-dammam': ('middle-east', 'Dammam', 'SA'),
    'il-tel-aviv': ('middle-east', 'Tel Aviv', 'IL'),
    'ae-abu-dhabi': ('middle-east', 'Abu Dhabi', 'AE'),
    'ae-dubai': ('middle-east', 'Dubai', 'AE'),
    'bh-bahrain': ('middle-east', 'Bahrain', 'BH'),
    'sa-jeddah': ('middle-east', 'Jeddah', 'SA'),
    'sa-riyadh': ('middle-east', 'Riyadh', 'SA'),
    'il-jerusalem': ('middle-east', 'Jerusalem', 'IL'),
    # Africa
    'za-johannesburg': ('africa', 'Johannesburg', 'ZA'),
    'za-cape-town': ('africa', 'Cape Town', 'ZA'),
    'ma-casablanca': ('africa', 'Casablanca', 'MA'),
    # Asia
    'jp-tokyo': ('asia', 'Tokyo', 'JP'),
    'kr-seoul': ('asia', 'Seoul', 'KR'),
    'hk-hong-kong': ('asia', 'Hong Kong', 'HK'),
    'sg-singapore': ('asia', 'Singapore', 'SG'),
    'in-pune': ('asia', 'Pune', 'IN'),
    'in-hyderabad': ('asia', 'Hyderabad', 'IN'),
    'id-jakarta': ('asia', 'Jakarta', 'ID'),
    'jp-osaka': ('asia', 'Osaka', 'JP'),
    'in-nagpur': ('asia', 'Nagpur', 'IN'),
    'in-jamnagar': ('asia', 'Jamnagar', 'IN'),
    'kr-busan': ('asia', 'Busan', 'KR'),
    'my-kuala-lumpur': ('asia', 'Kuala Lumpur', 'MY'),
    'in-chennai': ('asia', 'Chennai', 'IN'),
    'tw-taiwan': ('asia', 'Taiwan', 'TW'),
    'in-mumbai': ('asia', 'Mumbai', 'IN'),
    'in-delhi': ('asia', 'Delhi', 'IN'),
    'th-bangkok': ('asia', 'Bangkok', 'TH'),
    'in-bangalore': ('asia', 'Bangalore', 'IN'),
    'cn-beijing': ('asia', 'Beijing', 'CN'),
    'cn-ningxia': ('asia', 'Ningxia', 'CN'),
    'cn-china': ('asia', 'China', 'CN'),
    'kr-chuncheon': ('asia', 'Chuncheon', 'KR'),
    'my-johor': ('asia', 'Johor', 'MY'),
    'id-batam': ('asia', 'Batam', 'ID'),
    # Oceania
    'au-sydney': ('oceania', 'Sydney', 'AU'),
    'au-canberra': ('oceania', 'Canberra', 'AU'),
    'au-melbourne': ('oceania', 'Melbourne', 'AU'),
    'nz-auckland': ('oceania', 'Auckland', 'NZ'),
}

# Provider region -> location id. Azure regions not listed here go to AZURE_OTHER.
PROVIDERS = {
    # Google Cloud
    'gcp:africa-south1': 'za-johannesburg',
    'gcp:asia-east1': 'tw-taiwan',
    'gcp:asia-east2': 'hk-hong-kong',
    'gcp:asia-northeast1': 'jp-tokyo',
    'gcp:asia-northeast2': 'jp-osaka',
    'gcp:asia-northeast3': 'kr-seoul',
    'gcp:asia-south1': 'in-mumbai',
    'gcp:asia-south2': 'in-delhi',
    'gcp:asia-southeast1': 'sg-singapore',
    'gcp:asia-southeast2': 'id-jakarta',
    'gcp:asia-southeast3': 'th-bangkok',
    'gcp:australia-southeast1': 'au-sydney',
    'gcp:australia-southeast2': 'au-melbourne',
    'gcp:europe-central2': 'pl-warsaw',
    'gcp:europe-north1': 'fi-finland',
    'gcp:europe-north2': 'se-sweden',
    'gcp:europe-southwest1': 'es-madrid',
    'gcp:europe-west1': 'be-belgium',
    'gcp:europe-west10': 'de-berlin',
    'gcp:europe-west12': 'it-turin',
    'gcp:europe-west15': 'eu-west15',
    'gcp:europe-west2': 'gb-london',
    'gcp:europe-west3': 'de-frankfurt',
    'gcp:europe-west4': 'nl-amsterdam',
    'gcp:europe-west6': 'ch-zurich',
    'gcp:europe-west8': 'it-milan',
    'gcp:europe-west9': 'fr-paris',
    'gcp:me-central1': 'qa-doha',
    'gcp:me-central2': 'sa-dammam',
    'gcp:me-west1': 'il-tel-aviv',
    'gcp:northamerica-northeast1': 'ca-montreal',
    'gcp:northamerica-northeast2': 'ca-toronto',
    'gcp:northamerica-south1': 'mx-queretaro',
    'gcp:southamerica-east1': 'br-sao-paulo',
    'gcp:southamerica-west1': 'cl-santiago',
    'gcp:us-central1': 'us-iowa',
    'gcp:us-central2': 'us-central2',
    'gcp:us-east1': 'us-south-carolina',
    'gcp:us-east4': 'us-virginia',
    'gcp:us-east5': 'us-ohio',
    'gcp:us-east7': 'us-east7',
    'gcp:us-south1': 'us-dallas',
    'gcp:us-west1': 'us-oregon',
    'gcp:us-west2': 'us-los-angeles',
    'gcp:us-west3': 'us-salt-lake-city',
    'gcp:us-west4': 'us-las-vegas',
    'gcp:us-west8': 'us-west8',
    # Microsoft Azure
    'azure:australiacentral': 'au-canberra',
    'azure:australiacentral2': 'au-canberra',
    'azure:australiaeast': 'au-sydney',
    'azure:australiasoutheast': 'au-melbourne',
    'azure:austriaeast': 'at-vienna',
    'azure:belgiumcentral': 'be-belgium',
    'azure:brazilne': 'br-northeast',
    'azure:brazilse': 'br-rio',
    'azure:brazilsouth': 'br-sao-paulo',
    'azure:canadacentral': 'ca-toronto',
    'azure:canadaeast': 'ca-quebec',
    'azure:centralfrance': 'fr-paris',
    'azure:centralindia': 'in-pune',
    'azure:centralus': 'us-iowa',
    'azure:chilec': 'cl-santiago',
    'azure:denmarkeast': 'dk-copenhagen',
    'azure:eastasia': 'hk-hong-kong',
    'azure:eastus': 'us-virginia',
    'azure:eastus2': 'us-virginia',
    'azure:germanyn': 'de-berlin',
    'azure:germanywc': 'de-frankfurt',
    'azure:indiasouthcentral': 'in-hyderabad',
    'azure:indonesiacentral': 'id-jakarta',
    'azure:israelcentral': 'il-tel-aviv',
    'azure:israelnorthwest': 'il-tel-aviv',
    'azure:italynorth': 'it-milan',
    'azure:japaneast': 'jp-tokyo',
    'azure:japanwest': 'jp-osaka',
    'azure:jioindiacentral': 'in-nagpur',
    'azure:jioindiawest': 'in-jamnagar',
    'azure:koreacentral': 'kr-seoul',
    'azure:koreasouth': 'kr-busan',
    'azure:malaysiasouth': 'my-kuala-lumpur',
    'azure:malaysiawest': 'my-kuala-lumpur',
    'azure:mexicocentral': 'mx-queretaro',
    'azure:newzealandnorth': 'nz-auckland',
    'azure:northcentralus': 'us-chicago',
    'azure:northeurope': 'ie-ireland',
    'azure:northeurope2': 'ie-ireland',
    'azure:norwaye': 'no-oslo',
    'azure:norwayw': 'no-stavanger',
    'azure:polandcentral': 'pl-warsaw',
    'azure:qatarcentral': 'qa-doha',
    'azure:saudiarabiaeast': 'sa-dammam',
    'azure:southafricanorth': 'za-johannesburg',
    'azure:southafricawest': 'za-cape-town',
    'azure:southcentralus': 'us-san-antonio',
    'azure:southcentralus2': 'us-san-antonio',
    'azure:southeastasia': 'sg-singapore',
    'azure:southeastasia3': 'sg-singapore',
    'azure:southfrance': 'fr-marseille',
    'azure:southindia': 'in-chennai',
    'azure:spaincentral': 'es-madrid',
    'azure:swedencentral': 'se-sweden',
    'azure:swedensouth': 'se-sweden',
    'azure:switzerlandn': 'ch-zurich',
    'azure:switzerlandw': 'ch-geneva',
    'azure:taiwannorth': 'tw-taiwan',
    'azure:taiwannorthwest': 'tw-taiwan',
    'azure:uaecentral': 'ae-abu-dhabi',
    'azure:uaenorth': 'ae-dubai',
    'azure:uksouth': 'gb-london',
    'azure:ukwest': 'gb-cardiff',
    'azure:westcentralus': 'us-wyoming',
    'azure:westeurope': 'nl-amsterdam',
    'azure:westindia': 'in-mumbai',
    'azure:westus': 'us-bay-area',
    'azure:westus2': 'us-seattle',
    'azure:westus3': 'us-phoenix',
    # Vultr (country-city from its geofeed)
    'vultr:au-alexandria': 'au-sydney',
    'vultr:au-port-melbourne': 'au-melbourne',
    'vultr:br-osasco': 'br-sao-paulo',
    'vultr:ca-toronto': 'ca-toronto',
    'vultr:cl-santiago': 'cl-santiago',
    'vultr:de-frankfurt': 'de-frankfurt',
    'vultr:es-madrid': 'es-madrid',
    'vultr:fr-aubervilliers': 'fr-paris',
    'vultr:gb-london': 'gb-london',
    'vultr:gb-swinton': 'gb-manchester',
    'vultr:il-rosh-haayin': 'il-tel-aviv',
    'vultr:in-bangalore': 'in-bangalore',
    'vultr:in-mumbai': 'in-mumbai',
    'vultr:in-noida': 'in-delhi',
    'vultr:it-milan': 'it-milan',
    'vultr:jp-osaka': 'jp-osaka',
    'vultr:jp-shinagawa-ku': 'jp-tokyo',
    'vultr:kr-seoul': 'kr-seoul',
    'vultr:mx-santiago-de-queretaro': 'mx-queretaro',
    'vultr:nl-amsterdam': 'nl-amsterdam',
    'vultr:pl-warsaw': 'pl-warsaw',
    'vultr:se-spanga': 'se-sweden',
    'vultr:sg-singapore': 'sg-singapore',
    'vultr:us-atlanta': 'us-atlanta',
    'vultr:us-dallas': 'us-dallas',
    'vultr:us-eagan': 'us-minneapolis',
    'vultr:us-chicago': 'us-chicago',
    'vultr:us-elk-grove-village': 'us-chicago',
    'vultr:us-honolulu': 'us-honolulu',
    'vultr:us-kansas-city': 'us-kansas-city',
    'vultr:us-kent': 'us-seattle',
    'vultr:us-los-angeles': 'us-los-angeles',
    'vultr:us-maryland-heights': 'us-st-louis',
    'vultr:us-miami': 'us-miami',
    'vultr:us-piscataway': 'us-new-jersey',
    'vultr:us-santa-clara': 'us-bay-area',
    'vultr:us-springfield': 'us-ohio',
    'vultr:za-isando-gauteng': 'za-johannesburg',
    # Amazon Web Services (EC2)
    'aws:af-south-1': 'za-cape-town',
    'aws:ap-east-1': 'hk-hong-kong',
    'aws:ap-east-2': 'tw-taiwan',
    'aws:ap-northeast-1': 'jp-tokyo',
    'aws:ap-northeast-2': 'kr-seoul',
    'aws:ap-northeast-3': 'jp-osaka',
    'aws:ap-south-1': 'in-mumbai',
    'aws:ap-south-2': 'in-hyderabad',
    'aws:ap-southeast-1': 'sg-singapore',
    'aws:ap-southeast-2': 'au-sydney',
    'aws:ap-southeast-3': 'id-jakarta',
    'aws:ap-southeast-4': 'au-melbourne',
    'aws:ap-southeast-5': 'my-kuala-lumpur',
    'aws:ap-southeast-6': 'nz-auckland',
    'aws:ap-southeast-7': 'th-bangkok',
    'aws:ca-central-1': 'ca-montreal',
    'aws:ca-west-1': 'ca-calgary',
    'aws:cn-north-1': 'cn-beijing',
    'aws:cn-northwest-1': 'cn-ningxia',
    'aws:eu-central-1': 'de-frankfurt',
    'aws:eu-central-2': 'ch-zurich',
    'aws:eu-north-1': 'se-sweden',
    'aws:eu-south-1': 'it-milan',
    'aws:eu-south-2': 'es-madrid',
    'aws:eu-west-1': 'ie-ireland',
    'aws:eu-west-2': 'gb-london',
    'aws:eu-west-3': 'fr-paris',
    'aws:eusc-de-east-1': 'de-frankfurt',
    'aws:il-central-1': 'il-tel-aviv',
    'aws:me-central-1': 'ae-dubai',
    'aws:me-south-1': 'bh-bahrain',
    'aws:me-west-1': 'il-tel-aviv',
    'aws:mx-central-1': 'mx-queretaro',
    'aws:sa-east-1': 'br-sao-paulo',
    'aws:sa-west-1': 'cl-santiago',
    'aws:us-east-1': 'us-virginia',
    'aws:us-east-2': 'us-ohio',
    'aws:us-gov-east-1': 'us-gov-east',
    'aws:us-gov-west-1': 'us-gov-west',
    'aws:us-south-1': 'us-dallas',
    'aws:us-west-1': 'us-bay-area',
    'aws:us-west-2': 'us-oregon',
    # Oracle Cloud (OCI)
    'oci:af-casablanca-1': 'ma-casablanca',
    'oci:af-johannesburg-1': 'za-johannesburg',
    'oci:ap-batam-1': 'id-batam',
    'oci:ap-chuncheon-1': 'kr-chuncheon',
    'oci:ap-delhi-1': 'in-delhi',
    'oci:ap-hyderabad-1': 'in-hyderabad',
    'oci:ap-kulai-1': 'my-johor',
    'oci:ap-kulai-2': 'my-johor',
    'oci:ap-melbourne-1': 'au-melbourne',
    'oci:ap-mumbai-1': 'in-mumbai',
    'oci:ap-osaka-1': 'jp-osaka',
    'oci:ap-seoul-1': 'kr-seoul',
    'oci:ap-singapore-1': 'sg-singapore',
    'oci:ap-singapore-2': 'sg-singapore',
    'oci:ap-sydney-1': 'au-sydney',
    'oci:ap-tokyo-1': 'jp-tokyo',
    'oci:ca-montreal-1': 'ca-montreal',
    'oci:ca-toronto-1': 'ca-toronto',
    'oci:eu-amsterdam-1': 'nl-amsterdam',
    'oci:eu-dublin-3': 'ie-ireland',
    'oci:eu-frankfurt-1': 'de-frankfurt',
    'oci:eu-jovanovac-1': 'rs-belgrade',
    'oci:eu-madrid-1': 'es-madrid',
    'oci:eu-madrid-3': 'es-madrid',
    'oci:eu-marseille-1': 'fr-marseille',
    'oci:eu-milan-1': 'it-milan',
    'oci:eu-paris-1': 'fr-paris',
    'oci:eu-stockholm-1': 'se-sweden',
    'oci:eu-zurich-1': 'ch-zurich',
    'oci:il-jerusalem-1': 'il-jerusalem',
    'oci:me-abudhabi-1': 'ae-abu-dhabi',
    'oci:me-dubai-1': 'ae-dubai',
    'oci:me-jeddah-1': 'sa-jeddah',
    'oci:me-riyadh-1': 'sa-riyadh',
    'oci:mx-monterrey-1': 'mx-monterrey',
    'oci:mx-queretaro-1': 'mx-queretaro',
    'oci:sa-bogota-1': 'co-bogota',
    'oci:sa-riodejaneiro-2': 'br-rio',
    'oci:sa-santiago-1': 'cl-santiago',
    'oci:sa-saopaulo-1': 'br-sao-paulo',
    'oci:sa-valparaiso-1': 'cl-santiago',
    'oci:sa-vinhedo-1': 'br-sao-paulo',
    'oci:uk-cardiff-1': 'gb-cardiff',
    'oci:uk-london-1': 'gb-london',
    'oci:us-abilene-1': 'us-dallas',
    'oci:us-ashburn-1': 'us-virginia',
    'oci:us-boardman-1': 'us-oregon',
    'oci:us-chicago-1': 'us-chicago',
    'oci:us-dallas-1': 'us-dallas',
    'oci:us-desmoines-1': 'us-iowa',
    'oci:us-lenexa-1': 'us-kansas-city',
    'oci:us-phoenix-1': 'us-phoenix',
    'oci:us-quincy-1': 'us-seattle',
    'oci:us-saltlake-2': 'us-salt-lake-city',
    'oci:us-sanantonio-1': 'us-san-antonio',
    'oci:us-sanjose-1': 'us-bay-area',
    'oci:us-shawnee-1': 'us-kansas-city',
    # i3D.net (AS49544, by country from RIPEstat MaxMind GeoLite)
    'i3d:ae': 'ae-dubai',
    'i3d:ar': 'ar-buenos-aires',
    'i3d:au': 'au-sydney',
    'i3d:bg': 'bg-sofia',
    'i3d:br': 'br-sao-paulo',
    'i3d:ca': 'ca-toronto',
    'i3d:cl': 'cl-santiago',
    'i3d:cn': 'cn-china',
    'i3d:de': 'de-frankfurt',
    'i3d:es': 'es-madrid',
    'i3d:fr': 'fr-paris',
    'i3d:gb': 'gb-london',
    'i3d:hk': 'hk-hong-kong',
    'i3d:in': 'in-mumbai',
    'i3d:it': 'it-milan',
    'i3d:jp': 'jp-tokyo',
    'i3d:kr': 'kr-seoul',
    'i3d:mx': 'mx-queretaro',
    'i3d:nl': 'nl-amsterdam',
    'i3d:pl': 'pl-warsaw',
    'i3d:ro': 'ro-bucharest',
    'i3d:se': 'se-sweden',
    'i3d:sg': 'sg-singapore',
    'i3d:ua': 'ua-kyiv',
    'i3d:us': 'us-dallas',
    'i3d:za': 'za-johannesburg',
    # DigitalOcean (geofeed)
    'do:au-sydney': 'au-sydney',
    'do:ca-toronto': 'ca-toronto',
    'do:de-frankfurt': 'de-frankfurt',
    'do:gb-london': 'gb-london',
    'do:in-bangalore': 'in-bangalore',
    'do:nl-amsterdam': 'nl-amsterdam',
    'do:sg-singapore': 'sg-singapore',
    'do:us-clifton': 'us-new-jersey',
    'do:us-douglasville': 'us-atlanta',
    'do:us-kansas-city': 'us-kansas-city',
    'do:us-memphis': 'us-memphis',
    'do:us-north-bergen': 'us-new-jersey',
    'do:us-san-francisco': 'us-bay-area',
    'do:us-sandston': 'us-virginia',
    'do:us-santa-clara': 'us-bay-area',
    'do:us-secaucus': 'us-new-jersey',
    # Linode / Akamai (geofeed)
    'linode:au-melbourne': 'au-melbourne',
    'linode:au-sydney': 'au-sydney',
    'linode:br-sao-paulo': 'br-sao-paulo',
    'linode:ca-toronto': 'ca-toronto',
    'linode:cl-santiago': 'cl-santiago',
    'linode:co-bogota': 'co-bogota',
    'linode:de-berlin': 'de-berlin',
    'linode:de-frankfurt': 'de-frankfurt',
    'linode:de-hamburg': 'de-hamburg',
    'linode:es-madrid': 'es-madrid',
    'linode:fr-marseille': 'fr-marseille',
    'linode:fr-paris': 'fr-paris',
    'linode:gb-london': 'gb-london',
    'linode:id-jakarta': 'id-jakarta',
    'linode:in-chennai': 'in-chennai',
    'linode:in-mumbai': 'in-mumbai',
    'linode:it-milan': 'it-milan',
    'linode:jp-osaka': 'jp-osaka',
    'linode:jp-tokyo': 'jp-tokyo',
    'linode:mx-queretaro': 'mx-queretaro',
    'linode:my-kuala-lumpur': 'my-kuala-lumpur',
    'linode:nl-amsterdam': 'nl-amsterdam',
    'linode:no-oslo': 'no-oslo',
    'linode:nz-auckland': 'nz-auckland',
    'linode:se-stockholm': 'se-sweden',
    'linode:sg-singapore': 'sg-singapore',
    'linode:us-ashburn': 'us-virginia',
    'linode:us-atlanta': 'us-atlanta',
    'linode:us-cedar-knolls': 'us-new-jersey',
    'linode:us-chicago': 'us-chicago',
    'linode:us-denver': 'us-denver',
    'linode:us-fremont': 'us-bay-area',
    'linode:us-houston': 'us-houston',
    'linode:us-los-angeles': 'us-los-angeles',
    'linode:us-miami': 'us-miami',
    'linode:us-reno': 'us-las-vegas',
    'linode:us-richardson': 'us-dallas',
    'linode:us-tukwila': 'us-seattle',
    'linode:za-johannesburg': 'za-johannesburg',
    # Community observed CoD servers (zFF2/cod-server-list, non-major-cloud hosts)
    'cod:at-vienna': 'at-vienna',
    'cod:au-sydney': 'au-sydney',
    'cod:be-brussels': 'be-belgium',
    'cod:br-sao-paulo': 'br-sao-paulo',
    'cod:ch-zurich': 'ch-zurich',
    'cod:cl-santiago': 'cl-santiago',
    'cod:de-dusseldorf': 'de-frankfurt',
    'cod:de-falkenstein': 'de-frankfurt',
    'cod:de-frankfurt-am-main': 'de-frankfurt',
    'cod:es-madrid': 'es-madrid',
    'cod:fi-lappeenranta': 'fi-finland',
    'cod:fr-lauterbourg': 'fr-paris',
    'cod:fr-paris': 'fr-paris',
    'cod:fr-strasbourg': 'fr-paris',
    'cod:gb-canary-wharf': 'gb-london',
    'cod:gb-city-of-london': 'gb-london',
    'cod:gb-harlesden': 'gb-london',
    'cod:gb-london': 'gb-london',
    'cod:gb-maidenhead': 'gb-london',
    'cod:gb-putney': 'gb-london',
    'cod:gb-tower-hamlets': 'gb-london',
    'cod:hk-hong-kong': 'hk-hong-kong',
    'cod:ie-dublin': 'ie-ireland',
    'cod:it-milan': 'it-milan',
    'cod:jp-osaka': 'jp-osaka',
    'cod:jp-tokyo': 'jp-tokyo',
    'cod:kr-seoul': 'kr-seoul',
    'cod:nl-amsterdam': 'nl-amsterdam',
    'cod:nl-haarlem': 'nl-amsterdam',
    'cod:pl-warsaw': 'pl-warsaw',
    'cod:qa-doha': 'qa-doha',
    'cod:sa-dammam': 'sa-dammam',
    'cod:sg-singapore': 'sg-singapore',
    'cod:us-ashburn': 'us-virginia',
    'cod:us-atlanta': 'us-atlanta',
    'cod:us-bossier-city': 'us-dallas',
    'cod:us-bryan': 'us-dallas',
    'cod:us-chicago': 'us-chicago',
    'cod:us-claremore': 'us-dallas',
    'cod:us-dallas': 'us-dallas',
    'cod:us-daytona-beach': 'us-miami',
    'cod:us-des-moines': 'us-iowa',
    'cod:us-dulles': 'us-virginia',
    'cod:us-kansas-city': 'us-kansas-city',
    'cod:us-las-vegas': 'us-las-vegas',
    'cod:us-los-angeles': 'us-los-angeles',
    'cod:us-miami': 'us-miami',
    'cod:us-new-britain': 'us-new-jersey',
    'cod:us-new-york': 'us-new-jersey',
    'cod:us-phoenix': 'us-phoenix',
    'cod:us-richmond': 'us-virginia',
    'cod:us-salt-lake-city': 'us-salt-lake-city',
    'cod:us-san-antonio': 'us-san-antonio',
    'cod:us-san-francisco': 'us-bay-area',
    'cod:us-san-jose': 'us-bay-area',
    'cod:us-seattle': 'us-seattle',
    'cod:us-st-louis': 'us-st-louis',
    'cod:us-washington': 'us-virginia',
    'cod:za-cape-town': 'za-cape-town',
    'cod:za-johannesburg': 'za-johannesburg',
}


# Azure regions with no public city (new, test or staging): grouped in one location.
AZURE_OTHER = "us-azure-other"
# Google Cloud or Vultr regions that are newer than this version of the list.
NEW_REGIONS = "new-regions"
# Community CoD servers on smaller/bare-metal hosts without a mapped city.
COD_COMMUNITY = "cod-community"
COD_COMMUNITY_SEED = "cod-community-seed"

# Major cloud ASNs already covered by official provider IP lists above.
_MAJOR_ASNS = {
    "AS20473",   # Vultr / Choopa
    "AS15169",   # Google Cloud
    "AS396982",  # Google Cloud
    "AS8075",    # Microsoft Azure
    "AS16509",   # Amazon AWS
    "AS14618",   # Amazon AWS
    "AS49544",   # i3D.net
    "AS31898",   # Oracle Cloud
    "AS14061",   # DigitalOcean
    "AS63949",   # Linode / Akamai
}
_SKIP_ASNS = {"AS60229", "AS32934"}  # Demonware (matchmaking/auth), Facebook
_RESOLVERS = {
    "8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1", "9.9.9.9",
    "149.112.112.112", "208.67.222.222", "208.67.220.220",
    "64.6.64.6", "64.6.65.6", "77.88.8.8", "77.88.8.1",
}

# Vultr's official speed test servers, used by Test ping. Google Cloud and Azure have none.
PING = {
    "us-new-jersey": "nj-us", "us-chicago": "il-us", "us-atlanta": "ga-us", "us-miami": "fl-us",
    "us-dallas": "tx-us", "us-seattle": "wa-us", "us-los-angeles": "lax-ca-us", "us-bay-area": "sjo-ca-us",
    "us-honolulu": "hon-hi-us", "ca-toronto": "tor-ca", "mx-queretaro": "mex-mx", "br-sao-paulo": "sao-br",
    "cl-santiago": "scl-cl", "gb-london": "lon-gb", "gb-manchester": "man-uk", "fr-paris": "par-fr",
    "nl-amsterdam": "ams-nl", "de-frankfurt": "fra-de", "es-madrid": "mad-es", "pl-warsaw": "waw-pl",
    "se-sweden": "sto-se", "il-tel-aviv": "tlv-il", "za-johannesburg": "jnb-za", "in-mumbai": "bom-in",
    "in-delhi": "del-in", "in-bangalore": "blr-in", "sg-singapore": "sgp", "jp-tokyo": "hnd-jp",
    "jp-osaka": "osk-jp", "kr-seoul": "sel-kor", "au-sydney": "syd-au", "au-melbourne": "mel-au",
}


@dataclass
class Location:
    id: str
    name: str
    country: str
    region_id: str
    ranges: list[str]
    providers: list[str] = field(default_factory=list)
    ping_ips: list[str] = field(default_factory=list)


@dataclass
class Region:
    id: str
    name: str
    locations: list[Location]


@dataclass
class RegionList:
    generated: str
    regions: list[Region]
    scopes: dict[str, list[str]]  # every provider region -> ranges, for lookups

    def locations(self) -> list[Location]:
        return [l for r in self.regions for l in r.locations]

    def location(self, loc_id: str) -> Location | None:
        return next((l for l in self.locations() if l.id == loc_id), None)


def _fetch(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "PingDiff"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _parse_geofeed(text: str | None, prefix_name: str, out: dict[str, set[str]]) -> None:
    if not text:
        return
    lines = [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    for row in csv.reader(lines):
        if len(row) < 4 or not row[0].strip():
            continue
        cc = row[1].strip().lower()
        city = re.sub(r"[^a-z0-9]+", "-", row[3].lower()).strip("-")
        if cc and city:
            out.setdefault(f"{prefix_name}:{cc}-{city}", set()).add(row[0].strip())


def _slug(s: str) -> str:
    tr = str.maketrans("äöüßãõáéíóúàèìòùâêîôûñç", "aousaoaeiouaeiouaeiounc")
    return re.sub(r"[^a-z0-9]+", "-", s.lower().translate(tr)).strip("-")


def provider_scopes(
    gcp: dict | None,
    azure: dict | None,
    vultr: dict | None,
    aws: dict | None = None,
    oci: dict | None = None,
    i3d_geo: dict | None = None,
    i3d_ann: dict | None = None,
    do_csv: str | None = None,
    linode_csv: str | None = None,
    demonware_ann: dict | None = None,
    zff2: dict | None = None,
    geomate_txt: str | None = None,
) -> dict[str, list[str]]:
    """Every provider region -> its IP ranges (IPv4 and IPv6)."""
    out: dict[str, set[str]] = {}
    for p in (gcp or {}).get("prefixes", []):
        prefix = p.get("ipv4Prefix") or p.get("ipv6Prefix")
        if prefix:
            out.setdefault("gcp:" + p.get("scope", "global"), set()).add(prefix)
    for v in (azure or {}).get("values", []):
        if v.get("name", "").startswith("AzureCloud.") and v["name"] != "AzureCloud":
            out.setdefault("azure:" + v["name"][11:], set()).update(v["properties"]["addressPrefixes"])
    for sn in (vultr or {}).get("subnets", []):
        if not sn.get("ip_prefix"):
            continue
        city = re.sub(r"[^a-z0-9]+", "-", sn.get("city", "").lower()).strip("-")
        out.setdefault(f"vultr:{sn.get('alpha2code', '').lower()}-{city}", set()).add(sn["ip_prefix"])
    for p in (aws or {}).get("prefixes", []):
        if p.get("service") == "EC2" and p.get("region") and p["region"] != "GLOBAL" and p.get("ip_prefix"):
            out.setdefault("aws:" + p["region"], set()).add(p["ip_prefix"])
    for p in (aws or {}).get("ipv6_prefixes", []):
        if p.get("service") == "EC2" and p.get("region") and p["region"] != "GLOBAL" and p.get("ipv6_prefix"):
            out.setdefault("aws:" + p["region"], set()).add(p["ipv6_prefix"])
    for r in (oci or {}).get("regions", []):
        reg = r.get("region")
        if not reg:
            continue
        for c in r.get("cidrs", []):
            if c.get("cidr"):
                out.setdefault("oci:" + reg, set()).add(c["cidr"])
    i3d_seen: set[str] = set()
    for item in (i3d_geo or {}).get("data", {}).get("located_resources", []):
        res = item.get("resource")
        if not res:
            continue
        cc = next((l.get("country", "").lower() for l in item.get("locations", []) if l.get("country") not in ("", "?")), "")
        if cc:
            out.setdefault(f"i3d:{cc}", set()).add(res)
            i3d_seen.add(res)
    for p in (i3d_ann or {}).get("data", {}).get("prefixes", []):
        res = p.get("prefix")
        if res and res not in i3d_seen:
            out.setdefault("i3d:other", set()).add(res)
    _parse_geofeed(do_csv, "do", out)
    _parse_geofeed(linode_csv, "linode", out)
    for p in (demonware_ann or {}).get("data", {}).get("prefixes", []):
        if p.get("prefix"):
            out.setdefault("demonware:auth", set()).add(p["prefix"])
    zff2_all_24: set[str] = set()
    for row in (zff2 or {}).get("data", []):
        ip = row.get("ip")
        if not ip or ip in _RESOLVERS:
            continue
        asn = (row.get("asn") or "").upper()
        if asn in _SKIP_ASNS:
            continue
        try:
            a = ipaddress.ip_address(ip)
            if a.version != 4 or not a.is_global:
                continue
            cidr = str(ipaddress.ip_network(f"{ip}/24", strict=False))
        except ValueError:
            continue
        zff2_all_24.add(cidr)
        if asn in _MAJOR_ASNS:
            continue
        cc = (row.get("country_abbr") or "").strip().lower()
        city = _slug(row.get("city") or "")
        key = f"cod:{cc}-{city}" if cc and city else "cod:other"
        out.setdefault(key, set()).add(cidr)
    for line in (geomate_txt or "").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        ip = line.rsplit(":", 1)[0] if line.count(":") == 1 else line
        if ip in _RESOLVERS:
            continue
        try:
            a = ipaddress.ip_address(ip)
            if a.version != 4 or not a.is_global:
                continue
            cidr = str(ipaddress.ip_network(f"{ip}/24", strict=False))
        except ValueError:
            continue
        if cidr not in zff2_all_24:
            out.setdefault("cod:other", set()).add(cidr)
    return {k: sorted(v) for k, v in out.items() if v}


def build(scopes: dict[str, list[str]]) -> dict:
    """Puts every provider region into its location. Returns the saved list format."""
    locs: dict[str, dict] = {}
    for key in sorted(scopes):
        target = PROVIDERS.get(key)
        if target is None and key.startswith("azure:"):
            target = AZURE_OTHER
        if target is None and key.startswith("cod:"):
            target = COD_COMMUNITY
        if target is None and key.startswith("codseed:"):
            target = COD_COMMUNITY_SEED
        if target is None:
            if key in ("gcp:global", "demonware:auth"):
                continue  # worldwide/auth services, not regional game servers
            target = NEW_REGIONS  # a region newer than this version: still blocked by "Block all"
        loc = locs.setdefault(target, {"providers": [], "ranges": set()})
        loc["providers"].append(key)
        loc["ranges"].update(scopes[key])
    regions = []
    for region_id, region_name in REGIONS:
        items = []
        for loc_id, (rid, name, country) in LOCATIONS.items():
            if rid != region_id or loc_id not in locs:
                continue
            items.append({"id": loc_id, "name": name, "country": country,
                          "providers": locs[loc_id]["providers"], "ranges": sorted(locs[loc_id]["ranges"]),
                          "pingIps": [f"{PING[loc_id]}-ping.vultr.com"] if loc_id in PING else []})
        regions.append({"id": region_id, "name": region_name, "locations": items})
    return {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "regions": regions,
        "scopes": scopes,
    }


def _fetch_azure() -> dict | None:
    day = datetime.now(timezone.utc).date()
    for i in range(0, 42):
        d = (day - timedelta(days=i)).strftime("%Y%m%d")
        try:
            return json.loads(_fetch(AZURE_URL.format(date=d), timeout=60))
        except urllib.error.HTTPError:
            continue
    return None


def _fetch_json(url: str) -> dict | None:
    try:
        return json.loads(_fetch(url))
    except (OSError, ValueError):
        return None


def _fetch_text(url: str) -> str | None:
    try:
        return _fetch(url).decode("utf-8", "replace")
    except OSError:
        return None


def _bundled_seed_scopes() -> dict[str, list[str]]:
    """Load the bundled Ping-is-King community snapshot as a separate candidate group.

    These ranges are intentionally not mixed into verified provider locations. They
    remain separately selectable in the UI and are labelled as unverified candidates.
    """
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "pik_seed_catalog.json")
    try:
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
    except (OSError, ValueError):
        return {}

    out: dict[str, set[str]] = {}
    for field, scope in (
        ("geomate_cidrs", "codseed:geomate-snapshot"),
        ("cod_server_list_cidrs", "codseed:cod-server-list-snapshot"),
    ):
        for value in payload.get(field, []):
            try:
                net = ipaddress.ip_network(str(value), strict=False)
                if net.version == 4 and net.is_global:
                    out.setdefault(scope, set()).add(str(net))
            except ValueError:
                continue
    return {key: sorted(values) for key, values in out.items() if values}


def _merge_scopes(*groups: dict[str, list[str]]) -> dict[str, list[str]]:
    merged: dict[str, set[str]] = {}
    for group in groups:
        for key, values in group.items():
            merged.setdefault(key, set()).update(values)
    return {key: sorted(values) for key, values in merged.items() if values}


def update(data_dir: str) -> RegionList:
    """Downloads all lists, merges them and saves the result in data_dir."""
    gcp = json.loads(_fetch(GCP_URL))
    vultr = _fetch_json(VULTR_URL)
    try:
        azure = _fetch_azure()
    except (OSError, ValueError):
        azure = None
    aws = _fetch_json(AWS_URL)
    oci = _fetch_json(OCI_URL)
    i3d_geo = _fetch_json(I3D_GEO_URL)
    i3d_ann = _fetch_json(I3D_ANN_URL)
    do_csv = _fetch_text(DO_URL)
    linode_csv = _fetch_text(LINODE_URL)
    demonware_ann = _fetch_json(DEMONWARE_URL)
    zff2 = _fetch_json(ZFF2_URL)
    geomate_txt = _fetch_text(GEOMATE_URL)
    live_scopes = provider_scopes(
        gcp, azure, vultr, aws, oci, i3d_geo, i3d_ann, do_csv, linode_csv, demonware_ann, zff2, geomate_txt
    )
    seed_scopes = _bundled_seed_scopes()
    merged = build(_merge_scopes(live_scopes, seed_scopes))
    merged["sources"] = {
        "gcp": True,
        "azure": azure is not None,
        "vultr": vultr is not None,
        "aws": aws is not None,
        "oci": oci is not None,
        "i3d": (i3d_geo is not None or i3d_ann is not None),
        "do": do_csv is not None,
        "linode": linode_csv is not None,
        "zff2": zff2 is not None,
        "geomate": geomate_txt is not None,
        "pik_seed_snapshot": bool(seed_scopes),
    }
    merged["seed_snapshot"] = {
        "source_project": "COD Ping is King 2.1.4",
        "source_date": "2026-10-30",
        "candidate_cidrs": sum(len(v) for v in seed_scopes.values()),
        "verified": False,
    }
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, "regions.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(merged, f)
    os.replace(path + ".tmp", path)
    return parse(merged)


def load(data_dir: str) -> RegionList | None:
    try:
        with open(os.path.join(data_dir, "regions.json"), encoding="utf-8") as f:
            d = json.load(f)
        if "base_generated" in d or "zff2" not in d.get("sources", {}):
            return None  # list saved by an older version: build a new one
        return parse(d)
    except (OSError, ValueError, KeyError):
        return None


def parse(d: dict) -> RegionList:
    regions = []
    for r in d["regions"]:
        locs = [Location(l["id"], l["name"], l.get("country", ""), r["id"], l["ranges"],
                         l.get("providers", []), l.get("pingIps", []))
                for l in r["locations"] if l.get("ranges")]
        if locs:  # "Other" is empty unless a provider added a region
            regions.append(Region(r["id"], r["name"], locs))
    return RegionList(d.get("generated", ""), regions, d.get("scopes", {}))


class Lookup:
    """Finds the location (or provider region) of an IPv4 address."""

    def __init__(self, rl: RegionList):
        entries = []
        for loc in rl.locations():
            for r in loc.ranges:
                n = ipaddress.ip_network(r, strict=False)
                if n.version == 4:
                    entries.append((int(n.network_address), int(n.broadcast_address), loc.name))
        n_locs = len(entries)
        names = {
            "gcp": "Google Cloud", "azure": "Azure", "vultr": "Vultr",
            "aws": "AWS", "oci": "Oracle Cloud", "i3d": "i3D.net",
            "do": "DigitalOcean", "linode": "Linode", "demonware": "Demonware",
            "cod": "CoD server", "codseed": "Community snapshot candidate",
        }
        for scope, ranges in rl.scopes.items():
            prov, _, reg = scope.partition(":")
            if scope == "gcp:global":
                label = "Google global service"
            elif scope == "demonware:auth":
                label = "Demonware (matchmaking/auth)"
            else:
                label = f"{names.get(prov, prov)} {reg}"
            for r in ranges:
                n = ipaddress.ip_network(r, strict=False)
                if n.version == 4:
                    entries.append((int(n.network_address), int(n.broadcast_address), label))
        self._entries = entries
        self._generic = {e[2] for e in entries[n_locs:]}
        self._cache: dict[str, str] = {}

    def find(self, ip: str) -> str:
        if ip in self._cache:
            return self._cache[ip]
        try:
            a = int(ipaddress.IPv4Address(ip))
        except ValueError:
            return ""
        best = ""
        for lo, hi, name in self._entries:
            if lo <= a <= hi:
                if name not in self._generic:
                    best = name  # a named location wins over a generic provider label
                    break
                best = best or name
        self._cache[ip] = best
        return best
