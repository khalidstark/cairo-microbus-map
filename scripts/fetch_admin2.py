import requests, json, time
UA={"User-Agent":"giw26-cairo-microbus-map/0.1 (hackathon research)"}
q='[out:json][timeout:200];(relation["boundary"="administrative"]["admin_level"~"^(6|7|8)$"](29.75,30.95,30.3,31.75););out geom tags;'
for i in range(6):
    m=["https://overpass-api.de/api/interpreter","https://overpass.kumi.systems/api/interpreter","https://overpass.private.coffee/api/interpreter"][i%3]
    try: r=requests.post(m,data={"data":q},headers=UA,timeout=200)
    except Exception as e: print(e); continue
    if r.status_code==200: open("data/raw/osm/admin2.json","w").write(r.text); print(len(r.json()["elements"]),m); break
    print(r.status_code,m); time.sleep(10)
