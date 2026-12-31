"""Build the password-protected host variant on top of the published Online 2 source."""
import importlib.util
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "online2"
spec = importlib.util.spec_from_file_location("online2", OLD/"build.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
adapt_base = old.adapt


def adapt(folder):
    adapt_base(folder)
    path = folder / "plugin" / "online.c"
    # playit delivers to the PartyDeck password gate on UDP 5101. The game,
    # its HTTP service and its own relay use a separate loopback port.
    source = path.read_text("utf-8")
    line = next(s for s in source.splitlines() if 'snprintf(fields, sizeof fields,' in s and 'local_port' in s)
    new = old.replace(line, ', g_localPort);', ', 5101);')
    path.write_text(old.replace(source, line, new), encoding="utf-8", newline="\n")


def build():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        for name in ("internet.c","internet.h","check.c"):
            (target/name).write_bytes((OLD/name).read_bytes())
        (target/"README.md").write_bytes((HERE/"README.md").read_bytes())
        old.HERE = target
        old.adapt = adapt
        old.build()
        filename = old.V48.name
        original = OLD/filename
        with ZipFile(target/filename) as new:
            dll = new.read("HorizonConnect-Online.dll")
        with ZipFile(original) as before, ZipFile(HERE/filename,"w") as out:
            assert dll != before.read("HorizonConnect-Online.dll")
            for name in before.namelist():
                out.writestr(ZipInfo(name),before.read(name),compress_type=ZIP_DEFLATED)
            out.writestr(ZipInfo("HorizonConnect-Protected.dll"),dll,compress_type=ZIP_DEFLATED)
            out.writestr(ZipInfo("PROTECTED.md"),(HERE/"README.md").read_bytes(),compress_type=ZIP_DEFLATED)
    with ZipFile(original) as before, ZipFile(HERE/filename) as out:
        assert all(out.read(k)==before.read(k) for k in before.namelist())
    for name in (filename,"build.py","README.md"):
        data = (HERE/name).read_bytes()
        print(name,len(data),sha256(data).hexdigest())


if __name__=="__main__":
    build()
