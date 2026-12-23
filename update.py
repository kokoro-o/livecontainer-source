#!/usr/bin/env python3
import concurrent.futures, json, os, pathlib, plistlib, re, shutil, sys, tempfile, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parent
REPOS = [
 ('GestaltX','huami1314/GestaltX',None),
 ('WQManager','hseons/WQManager',r'(?i)^WQManager.*\.ipa$'), ('iPadn','mengangs/ipadn',r'(?i)^(?!.*lite).*\.ipa$'),
 ('HGhubX','zxsos/HGhubX',None), ('AniCh','Sle2p/AniCh',None),
 ('Beans Music','XIaodou0416/Beans-Music',None), ('Cloudn','mengangs/Cloudn',None),
 ('Erosion-CN','Kianuni/Erosion-CN',None), ('Kazumi','Predidit/Kazumi',None),
 ('Andarium','imxieyi/Kernarium',None),
 ('Regitela','ichitaso/Regitela',None),
 ('Henge','Leviidev/Henge',None),
 ('placard','frs0n/placard',None),
 ('Camlo','Kianuni/Camlo',None),
 ('WCLab','huami1314/WCLab',None),
 ('iReloc','copymuse/iReloc',None),
 ('AirBeep','LinkPass888/AirBeep',None),
 ('Facet','huami1314/Facet',None),
 ('BattLab','huami1314/BattLab',None),
 ('Samae','Mikasa-san/Samae',None),
]
SOURCES = [
 ('One','https://yu9191.pages.dev/altsource.json'),
 ('WQ Files','https://raw.githubusercontent.com/kolbicz/WQFiles/main/source.json'),
]
# 官网直链 IPA（无 GitHub Release）；链接带版本号，出新版需手动改 URL
DIRECT = [
 ('PicACG','https://manhuabika.com/down/ipa/PicACG-v2.5.85-unsigned.ipa','PicACG','来自官网 manhuabika.com 的未签名 IPA。','https://manhuabika.com/icons/apple-touch-icon-180x180.png'),
]

def get(url):
 headers={'User-Agent':'Personal-LiveContainer-Source','Accept':'application/vnd.github+json'}
 if url.startswith('https://api.github.com/') and os.getenv('GH_TOKEN'):
  headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
 with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=120) as r: return r.read()

def release_app(item, previous):
 name, repo, pattern = item
 releases=json.loads(get('https://api.github.com/repos/'+repo+'/releases?per_page=20'))
 release = asset = None
 for candidate in releases:
  if candidate.get('draft') or candidate.get('prerelease'): continue
  matches=[a for a in candidate.get('assets',[]) if a['name'].lower().endswith('.ipa') and (not pattern or re.search(pattern,a['name']))]
  if matches:
   if len(matches)!=1: raise ValueError('多个 IPA，需要指定选择规则: '+', '.join(a['name'] for a in matches))
   release,asset=candidate,matches[0]; break
 if not asset: raise ValueError('没有公开的正式版 IPA')
 url=asset['browser_download_url']
 old=previous.get(repo)
 if old and old.get('versions',[{}])[0].get('downloadURL')==url:
  return old
 with tempfile.TemporaryFile(dir=ROOT) as f:
  req=urllib.request.Request(url,headers={'User-Agent':'Personal-LiveContainer-Source'})
  with urllib.request.urlopen(req,timeout=120) as r: shutil.copyfileobj(r,f,1024*1024)
  f.seek(0)
  with zipfile.ZipFile(f) as z:
   paths=[n for n in z.namelist() if re.fullmatch(r'Payload/[^/]+\.app/Info\.plist',n)]
   if len(paths)!=1: raise ValueError('IPA 内找不到唯一主应用 Info.plist')
   info=plistlib.loads(z.read(paths[0]))
 version=str(info.get('CFBundleShortVersionString') or release['tag_name'].lstrip('v'))
 entry={'name':name,'bundleIdentifier':info['CFBundleIdentifier'],'developerName':repo.split('/')[0],
        'localizedDescription':'来自 GitHub 官方项目 '+repo+'。',
        'iconURL':'https://github.com/'+repo.split('/')[0]+'.png',
        'versions':[{'version':version,'date':release['published_at'],'downloadURL':url,'size':asset['size']}],
        'xGithubRepository':repo}
 if info.get('MinimumOSVersion'): entry['versions'][0]['minOSVersion']=str(info['MinimumOSVersion'])
 return entry

def direct_app(item, previous):
 name,url,developer,description,icon=item
 old=previous.get(url)
 if old: return old
 with tempfile.TemporaryFile(dir=ROOT) as f:
  req=urllib.request.Request(url,headers={'User-Agent':'Personal-LiveContainer-Source'})
  with urllib.request.urlopen(req,timeout=120) as r:
   modified=r.headers.get('Last-Modified'); shutil.copyfileobj(r,f,1024*1024)
  size=f.tell(); f.seek(0)
  with zipfile.ZipFile(f) as z:
   paths=[n for n in z.namelist() if re.fullmatch(r'Payload/[^/]+\.app/Info\.plist',n)]
   if len(paths)!=1: raise ValueError('IPA 内找不到唯一主应用 Info.plist')
   info=plistlib.loads(z.read(paths[0]))
 date='1970-01-01T00:00:00Z'
 if modified:
  import email.utils
  date=email.utils.parsedate_to_datetime(modified).strftime('%Y-%m-%dT%H:%M:%SZ')
 entry={'name':name,'bundleIdentifier':info['CFBundleIdentifier'],'developerName':developer,
        'localizedDescription':description,'iconURL':icon,
        'versions':[{'version':str(info.get('CFBundleShortVersionString') or ''),'date':date,'downloadURL':url,'size':size}]}
 if info.get('MinimumOSVersion'): entry['versions'][0]['minOSVersion']=str(info['MinimumOSVersion'])
 return entry

def source_app(item):
 name,url=item
 data=json.loads(get(url)); apps=data['apps']
 if len(apps)!=1: raise ValueError('源包含多个应用，需核对选择')
 return apps[0]

def main():
 out=ROOT/'source.json'
 old=json.loads(out.read_text()) if out.exists() else {}
 previous={a.get('xGithubRepository'):a for a in old.get('apps',[]) if a.get('xGithubRepository')}
 previous_source={a.get('xSourceURL'):a for a in old.get('apps',[]) if a.get('xSourceURL')}
 previous_direct={a.get('xDirectURL'):a for a in old.get('apps',[]) if a.get('xDirectURL')}
 apps=[None]*(len(REPOS)+len(SOURCES)+len(DIRECT)); errors=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
  jobs={pool.submit(release_app,item,previous):(i,item[0],item[1],'repo') for i,item in enumerate(REPOS)}
  jobs.update({pool.submit(source_app,item):(len(REPOS)+i,item[0],item[1],'source') for i,item in enumerate(SOURCES)})
  jobs.update({pool.submit(direct_app,item,previous_direct):(len(REPOS)+len(SOURCES)+i,item[0],item[1],'direct') for i,item in enumerate(DIRECT)})
  for future in concurrent.futures.as_completed(jobs):
   i,name,key,kind=jobs[future]
   try:
    app=future.result()
    if kind=='source': app['xSourceURL']=key
    if kind=='direct': app['xDirectURL']=key
    apps[i]=app; print('OK',name, app.get('versions',[{}])[0].get('version'),flush=True)
   except Exception as e:
    apps[i]=({'source':previous_source,'direct':previous_direct}.get(kind,previous)).get(key)
    errors.append(name+': '+str(e)); print('ERROR',errors[-1],flush=True)
 apps=[a for a in apps if a]
 apps.sort(key=lambda app: app['name'].casefold())
 ids=[a['bundleIdentifier'] for a in apps]
 if len(ids)!=len(set(ids)): raise ValueError('应用 bundleIdentifier 重复')
 if not apps: raise ValueError('没有可用应用，拒绝覆盖原有源')
 result={'name':'个人 LiveContainer 应用源','identifier':'personal.livecontainer.source','subtitle':'GitHub 项目更新聚合','apps':apps,'news':[]}
 out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if errors:
  print('更新不完整；已有条目已保留。',file=sys.stderr)
  return 1
 return 0
if __name__=='__main__': sys.exit(main())
