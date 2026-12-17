# Regional ping references

PingDiff tests public network endpoints only when requested. They are separate from the game address ranges used for blocking. The mapping lives in [store.py](pingdiff/store.py), [regions.py](pingdiff/regions.py) and [probes.py](pingdiff/probes.py).

- [Vultr](https://www.vultr.com/resources/faq/#downloadspeedfiles) and [Google Cloud](https://cloud.google.com/compute/docs/regions-zones)
- [Amazon EC2](https://docs.aws.amazon.com/general/latest/gr/ec2-service.html) and [Amazon EC2 China](https://docs.amazonaws.cn/en_us/ec2/latest/devguide/ec2-endpoints.html)
- [Oracle Cloud](https://docs.oracle.com/en-us/iaas/Content/General/Concepts/regions.htm) and [Azure Speed Test](https://github.com/richorama/AzureSpeedTest2/blob/master/lib/locations.js)
- [ITLDC](https://www.itldc.com/en/lg) and [DataPacket](https://www.datapacket.com/looking-glass/denver)

A regional endpoint may use a different route or facility from the game. A successful test does not establish that a game server is running in that city.
