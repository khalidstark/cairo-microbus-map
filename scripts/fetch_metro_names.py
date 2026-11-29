import json, requests, os, time
UA={"User-Agent":"giw26-cairo-microbus-map/0.1 (hackathon research)"}
rel=json.load(open('data/raw/osm/routes.json'))['elements']
ids=sorted({m['ref'] for e in rel if e['tags'].get('route') in('subway',) or e['tags'].get('ref')=='LRT' or e['tags'].get('route')=='monorail' for m in e['members'] if m['type']=='node'})
q='[out:json][timeout:120];node(id:%s);out tags;'%','.join(map(str,ids))
for m in ["https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter","https://overpass.kumi.systems/api/interpreter"]:
    r=requests.post(m,data={"data":q},headers=UA,timeout=200)
    if r.status_code==200: open('data/raw/osm/metro_nodes.json','w').write(r.text); print(len(r.json()['elements']),m); break
    print(r.status_code,m); time.sleep(10)
