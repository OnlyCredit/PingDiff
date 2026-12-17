"""Public regional latency references. No game addresses or game traffic."""
from functools import lru_cache
from time import sleep

# Published by ITLDC and DataPacket at /en/lg and /looking-glass.
ECHO = {
    "217.12.210.3": "Kyiv",
    "82.117.255.25": "Bucharest",
    "121.127.45.65": "Copenhagen",
    "95.173.205.1": "Oslo",
    "185.180.12.40": "Vienna",
    "84.17.63.68": "Denver",
    "37.19.216.1": "Houston",
    "79.127.173.1": "Auckland",
    "89.222.110.1": "Kuala Lumpur",
}
OCI = {
    "sa-bogota-1":"Bogota", "eu-marseille-1":"Marseille",
    "il-jerusalem-1":"Jerusalem", "eu-turin-1":"Turin",
    "mx-monterrey-1":"Monterrey", "af-casablanca-1":"Casablanca",
    "me-riyadh-1":"Riyadh", "me-jeddah-1":"Jeddah",
    "ap-chuncheon-1":"Chuncheon", "me-abudhabi-1":"Abu Dhabi",
    "me-dubai-1":"Dubai", "us-phoenix-1":"Phoenix",
}
# Regional storage tests from richorama/AzureSpeedTest2, lib/locations.js.
AZURE = {
    "stukw08516.z35":"Cardiff", "speedtestcae18632.z27":"Quebec City",
    "stei08516.z30":"Chennai", "stci08318.z29":"Pune",
    "speedtestkoreasout18632.z32":"Busan",
    "speedtestapac18632.z24":"Canberra", "jioindiawest47365.z1":"Jamnagar",
    "speedtestscus18632.z21":"San Antonio",
}
EXTRA = {
    **ECHO,
    **{f"objectstorage.{r}.oraclecloud.com":n for r,n in OCI.items()},
    **{f"{r}.web.core.windows.net":n for r,n in AZURE.items()},
    "ec2.cn-north-1.amazonaws.com.cn":"Beijing",
    "ec2.cn-northwest-1.amazonaws.com.cn":"Ningxia",
    "compute.asia-southeast3.rep.googleapis.com":"Bangkok",
}

def provider(host):
    if host in ECHO:
        return "ITLDC" if ECHO[host] in ("Kyiv","Bucharest") else "DataPacket"
    if host.endswith(".oraclecloud.com"):
        return "Oracle Cloud"
    if host.endswith(".windows.net"):
        return "Azure"
    return "AWS" if host.startswith("ec2.") else "Google Cloud"

@lru_cache(maxsize=1)
def _api():
    import ctypes as c
    dll = c.WinDLL("iphlpapi.dll", use_last_error=True)
    dll.IcmpCreateFile.restype = c.c_void_p
    dll.IcmpCloseHandle.argtypes = [c.c_void_p]
    dll.IcmpSendEcho.argtypes = [c.c_void_p,c.c_uint32,c.c_void_p,c.c_uint16,
                                 c.c_void_p,c.c_void_p,c.c_uint32,c.c_uint32]
    dll.IcmpSendEcho.restype = c.c_uint32
    return dll

def echo(host, count):
    """Use Windows ICMP directly without opening console windows."""
    import ctypes as c
    import socket
    if host not in ECHO:
        raise ValueError("Unknown ping reference")
    api = _api()
    handle = api.IcmpCreateFile()
    if handle in (None,c.c_void_p(-1).value):
        raise c.WinError(c.get_last_error())
    try:
        addr = int.from_bytes(socket.inet_aton(host),"little")
        payload = c.create_string_buffer(b"PingDiff")
        reply = (c.c_uint32*64)()
        samples = []
        for i in range(count):
            if i:
                sleep(.075)
            ok = api.IcmpSendEcho(handle,addr,payload,8,None,reply,c.sizeof(reply),1400)
            samples.append(reply[2] if ok and reply[1] == 0 and reply[0] == addr else -1)
        return samples
    finally:
        api.IcmpCloseHandle(handle)
