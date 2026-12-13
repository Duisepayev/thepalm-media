import json,sys,urllib.request
for name,voice,text in json.load(open(sys.argv[1])):
    r=urllib.request.Request('https://api.heygen.com/v3/voices/speech',data=json.dumps({'text':text,'voice_id':voice}).encode(),headers={'Content-Type':'application/json'})
    d=json.load(urllib.request.urlopen(r))['data']
    urllib.request.urlretrieve(d.get('audio_url') or d.get('url'),name+'.mp3'); print(name,'ok')
