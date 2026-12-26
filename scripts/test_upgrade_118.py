import pathlib,subprocess,time,xml.etree.ElementTree as ET, re,sys,hashlib
app='com.dualai.app'
def adb(*args):
    return subprocess.check_output(['adb',*map(str,args)],timeout=90).decode('utf-8',errors='replace').strip()
def shell(*args):
    return adb('shell',*args)
def find(text, tap=False):
    visible=[]
    for _ in range(6):
        time.sleep(.65)
        try:
            shell('uiautomator','dump','/sdcard/dual.xml')
            root=ET.fromstring(adb('exec-out','cat','/sdcard/dual.xml'))
        except Exception: continue
        visible=[]
        for e in root.iter('node'):
            s=e.get('text','') or e.get('content-desc','')
            if s:visible.append(s)
            if s.strip()!=text:continue
            x,y,X,Y=map(int,re.findall(r'\d+', e.get('bounds','')))
            if X<=x or Y<=y: continue
            if tap:shell('input','tap',(x+X)//2,(y+Y)//2)
            print('tap' if tap else 'verified',text,flush=True)
            return
    raise RuntimeError((text,visible[:50]))
def launch():
    shell('am','start','-W','-n',app+'/.MainActivity')
    find('首页')
def manual():
    find('选号',True)
    find('手动选号',True)
    find('手选草稿')
def apk(folder):
    f=next(pathlib.Path(folder).rglob('app-release.apk'))
    print(folder,hashlib.sha256(f.read_bytes()).hexdigest(),flush=True)
    return str(f)
old,new=apk('old'),apk('new')
print(adb('install',old))
assert 'versionName=1.1.4' in shell('dumpsys','package',app)
launch()
manual()
find('01',True)
find('已选 1 / 6 个')
find('超级大乐透',True)
find('已选 0 / 5 个')
find('02',True)
find('03',True)
find('已选 2 / 5 个')
find('首页',True)
time.sleep(2)
shell('am','force-stop',app)
print(adb('install','-r',new))
assert 'versionName=1.1.8' in shell('dumpsys','package',app)
launch()
find('V1.1.8')
manual()
find('已选 1 / 6 个')
find('01',True)
find('已选 0 / 6 个')
find('超级大乐透',True)
find('已选 2 / 5 个')
find('02',True)
find('已选 1 / 5 个')
find('03',True)
find('已选 0 / 5 个')
find('双色球',True)
find('已选 0 / 6 个')
print('UPGRADE_DRAFTS_OK')
