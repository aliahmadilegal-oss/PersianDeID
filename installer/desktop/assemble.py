"""Build AI Desktop from an unpacked baseline, WebView2 SDK and Windows wheels."""
import hashlib
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from build import launcher
from inputs import verify_dependencies
base, sdk, wheels, out = map(lambda s: Path(s).resolve(), sys.argv[1:])
out.mkdir(parents=True, exist_ok=False)
build = out/'tmp'/'setup'
build.mkdir(parents=True)
(out/'design').mkdir()

def digest(path):
    with path.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()

def check(folder, inventory):
    for line in inventory.read_text().splitlines():
        h, name = line.split('  ', 1)
        if digest(folder/name) != h:
            raise ValueError(name)

check(base, base/'MANIFEST.sha256')
verify_dependencies(wheels)
# One Windows product version for all project-owned files in this build.
version = re.search(r'^!define PD_VERSION "([0-9]+(?:\.[0-9]+){3})"$',
                    (here/'desktop.nsi').read_text(), re.M)[1]
numbers = version.split('.')
(build/'product.h').write_text(
    f'#define PD_NUMBERS {",".join(numbers)}\n#define PD_VERSION "{version}"\n')
(build/'Version.cs').write_text(
    'using System.Reflection;\n'
    f'[assembly: AssemblyVersion("{version}")]\n'
    f'[assembly: AssemblyFileVersion("{version}")]\n'
    f'[assembly: AssemblyInformationalVersion("{version}")]\n')
for n in ('desktop.nsi','check.py','install.py','spec.json','worker.py','progress.c','progress.rc'):
    shutil.copyfile(here/n, build/n)
shutil.copyfile(here.parent/'studio.ico', build/'studio.ico')
stage = out/'stage'
shutil.copytree(base, stage)
(stage/'MANIFEST.sha256').unlink()
launcher_work = out/'launcher'
launcher_work.mkdir()
launcher(launcher_work, stage/'PersianDeID Studio.exe', version, numbers, product='PersianDeID')
shutil.copytree(stage/'runtime', build/'base/runtime')
subprocess.run(['git','apply','--whitespace=nowarn',str(here/'studio.patch')], cwd=stage, check=True)
check(stage, here/'application.sha256')
if digest(sdk) != 'ce932a5fc2e49a050839434eec3d31f8ff0b7cb8e2ffcc79cb541b256f4b1f2b':
    raise ValueError('Incorrect WebView2 package')
shell = build/'shell'
shell.mkdir()
with ZipFile(sdk) as z:
    for item in ('lib/net462/Microsoft.Web.WebView2.Core.dll','lib/net462/Microsoft.Web.WebView2.WinForms.dll',
                 'runtimes/win-x64/native/WebView2Loader.dll','LICENSE.txt','NOTICE.txt'):
        name=Path(item).name
        (shell/('WebView2-'+name if name.endswith('.txt') else name)).write_bytes(z.read(item))
subprocess.run(['mcs','-target:winexe','-platform:x64','-optimize+','-win32icon:studio.ico',
                '-r:System.Drawing','-r:System.Windows.Forms','-r:shell/Microsoft.Web.WebView2.Core.dll',
                '-r:shell/Microsoft.Web.WebView2.WinForms.dll','-out:shell/StudioWindow.exe','Version.cs',str(here/'Window.cs')],cwd=build,check=True)
shutil.copytree(shell,stage/'desktop')
shutil.copytree(wheels,stage/'vendor',dirs_exist_ok=True,ignore=lambda path, names: {'bin'} if Path(path) == wheels else set())
models=json.loads((here/'spec.json').read_text())
files=sorted(p.relative_to(stage).as_posix() for p in stage.rglob('*') if p.is_file())
with ZipFile(build/'payload.zip','w',ZIP_DEFLATED,compresslevel=6) as z:
    for name in files:
        z.write(stage/name,name)
(build/'digest').write_text(digest(build/'payload.zip'))
files.extend(['check.py','MODEL-SOURCES.json','AI-test.json','AI-error.log','AI-NOTICE.txt'])
for key,m in models.items():
    files.extend('models/'+key+'/'+n for n in [*m['files'],'persiandeid_model_revision.json'])
dirs=set()
with (build/'ai.nsh').open('w') as f:
    def command(op,name):
        if any(c in name for c in '*?"\n\r'):
            raise ValueError(name)
        print(op+' "$INSTDIR\\'+name.replace('/','\\').replace('$','$$')+'"',file=f)
    for name in files:
        command('Delete',name)
        dirs.update(Path(name).parents)
    for folder in sorted(dirs,reverse=True):
        if folder!=Path('.'):
            command('RMDir',folder.as_posix())
subprocess.run(['bash',str(here/'make.sh')],cwd=build,check=True)
print(out/'design')
