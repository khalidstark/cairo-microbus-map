import requests, time, json, os
UA={"User-Agent":"giw26-cairo-microbus-map/0.1 (hackathon research)"}
q='[out:json][timeout:200];(relation["boundary"="administrative"]["admin_level"~"^(4|5|6)$"](29.7,30.9,30.3,31.9););out geom tags;'
for i in range(6):
    m=["https://overpass.kumi.systems/api/interpreter","https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter"][i%3]
    r=requests.post(m,data={"data":q},headers=UA,timeout=300)
    if r.status_code==200: open("data/raw/osm/admin.json","w").write(r.text); print(len(r.json()["elements"]),m); break
    print(r.status_code,m); time.sleep(15)
