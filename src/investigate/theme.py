"""The one look every page shares: "Case desk", paper folders on a green desk.

Colors follow the computer's light or dark setting (`light-dark()`), the accent is ink blue. The
fonts ship in `fonts/` and are embedded as data URIs, so a Report is one file that needs no
network, and every page's policy allows `font-src data:`. No page that uses this has a script of
its own: the style is the only inline code and is allowed by hash.
"""

from __future__ import annotations

import base64
import functools
from html import escape
from importlib import resources

# (family, weight, file). Zilla Slab for text, Courier Prime for labels. Licenses: fonts/OFL.txt.
_FONTS = (
    ("Zilla Slab", 400, "zilla4.woff2"),
    ("Zilla Slab", 600, "zilla6.woff2"),
    ("Zilla Slab", 700, "zilla7.woff2"),
    ("Courier Prime", 400, "courier4.woff2"),
    ("Courier Prime", 700, "courier7.woff2"),
)

VERDICTS = ("confirmed", "partly_true", "outdated", "unverified", "wrong")
VERDICT_LABELS = {
    "confirmed": "Bestätigt",
    "partly_true": "Teilweise wahr",
    "outdated": "Veraltet",
    "unverified": "Unbelegt",
    "wrong": "Falsch",
}
KIND_LABELS = {"investigation": "Recherche", "fact-check": "Faktencheck"}
DEPTH_LABELS = {"quick": "Schnell", "standard": "Standard", "deep": "Tief"}
STATUS_LABELS = {
    "queued": "Wartet",
    "running": "Läuft",
    "completed": "Fertig",
    "partial": "Teilweise",
    "failed": "Fehlgeschlagen",
}
_MONTHS = (
    "Jan.",
    "Feb.",
    "März",
    "Apr.",
    "Mai",
    "Juni",
    "Juli",
    "Aug.",
    "Sept.",
    "Okt.",
    "Nov.",
    "Dez.",
)
_DAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


def short_date(moment) -> str:
    """\"14. Dez.\" for a datetime."""
    return f"{moment.day}. {_MONTHS[moment.month - 1]}"


def long_date(moment) -> str:
    """\"Montag, 14. Dez., 23:52\" for a datetime."""
    return f"{_DAYS[moment.weekday()]}, {short_date(moment)}, {moment:%H:%M}"


def count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


_ICONS = {
    "confirmed": '<path d="M3 8.5 6.5 12 13 4.5"/>',
    "partly_true": '<circle cx="8" cy="8" r="5.5"/><path d="M8 2.5a5.5 5.5 0 0 1 0 11z" '
    'fill="currentColor"/>',
    "outdated": '<circle cx="8" cy="8" r="5.5"/><path d="M8 4.6V8l2.4 1.6"/>',
    "unverified": '<path d="M5.4 6a2.6 2.6 0 1 1 3.9 2.3c-.9.5-1.3 1-1.3 1.9M8 12.6v.1"/>',
    "wrong": '<path d="m4 4 8 8M12 4l-8 8"/>',
}
_PLUS = (
    '<svg class="plus" width="1em" height="1em" viewBox="0 0 16 16" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">'
    '<path d="M8 3v10M3 8h10"/></svg>'
)

DEPTH_MINUTES = {"quick": 5, "standard": 15, "deep": 45}


def verdict_icon(verdict: str) -> str:
    """The Verdict's small icon; an unknown Verdict gets none. Always drawn beside its word."""
    path = _ICONS.get(verdict)
    if path is None:
        return ""
    return (
        '<svg class="vi" width="13" height="13" viewBox="0 0 16 16" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{path}</svg>'
    )


def verdict_stamp(verdict: str) -> str:
    """The Verdict as a rubber stamp: its icon and its word, so color is never the only sign."""
    label = VERDICT_LABELS.get(verdict, verdict)
    return (
        f'<span class="stamp {verdict_class(verdict)}">{verdict_icon(verdict)}'
        f"{escape(label)}</span>"
    )


def verdict_class(verdict: str) -> str:
    return f"v-{verdict}" if verdict in _ICONS else "v-unverified"


@functools.cache
def font_css() -> str:
    folder = resources.files("investigate") / "fonts"
    rules = []
    for family, weight, name in _FONTS:
        data = base64.b64encode((folder / name).read_bytes()).decode("ascii")
        rules.append(
            f'@font-face{{font-family:"{family}";font-weight:{weight};font-display:swap;'
            f'src:url(data:font/woff2;base64,{data}) format("woff2")}}'
        )
    return "".join(rules)


STYLE = """\
:root{color-scheme:light dark}
*,*::before,*::after{box-sizing:border-box}
body{margin:0}
h1,h2,h3,h4,p,ul,ol,dl,dd,figure,blockquote{margin:0;padding:0}
ul,ol{list-style:none}
.pg{--bg:light-dark(#8fa899,#122019);--fg:light-dark(#20241f,#e7e3d6);\
--pa:light-dark(#fbfaf5,#2b2f2b);--fo:light-dark(#e3bd78,#6a5025);\
--fo2:light-dark(#d3a95f,#57411d);--mu:light-dark(#4d5249,#b4b3a1);\
--ln:light-dark(#c9cdc4,#454a43);--fi:light-dark(#2a2211,#f3e6c8);\
--ac:light-dark(#23508a,#93bbee);--onac:light-dark(#fff,#10151c);\
--bad:light-dark(#a3271d,#ff9585);--ok:light-dark(#1d6b43,#83cfa4);\
--sh:0 1px 1px rgb(0 0 0/.18),0 7px 16px rgb(0 0 0/.24);\
position:relative;z-index:0;container-type:inline-size;min-height:100vh;color:var(--fg);\
background:radial-gradient(90% 70% at 26% 0,light-dark(#b3c7ba,#24402f),transparent 70%),\
var(--bg);font:400 16px/1.48 "Zilla Slab",Rockwell,"Courier New",serif;\
font-variant-numeric:lining-nums;padding:20px clamp(16px,3cqw,36px) 50px;overflow:clip;\
-webkit-font-smoothing:antialiased;text-wrap:pretty}
a{color:inherit;text-decoration:none;cursor:pointer}
.pg a:focus-visible,.pg button:focus-visible,.pg input:focus-visible,.pg select:focus-visible,\
.pg textarea:focus-visible,.pg summary:focus-visible{outline:2px solid var(--ac);\
outline-offset:3px}
button,input,select,textarea{font:inherit;color:inherit;letter-spacing:inherit}
button{cursor:pointer}
code,pre{font-family:"Courier Prime",ui-monospace,Consolas,monospace;font-size:.9em}
svg{display:block}.vi,.plus{display:inline-block;vertical-align:-.12em;flex:none}
[hidden]{display:none!important}
h1,h2,h3{text-wrap:balance}
.ty,.meta,.lab{font-family:"Courier Prime",Consolas,monospace}
.meta{font-size:13.5px;line-height:1.4;color:var(--mu)}
header{display:flex;align-items:center;gap:20px;margin-bottom:22px;flex-wrap:wrap}
header .logo{font-weight:700;font-size:27px;letter-spacing:-.01em;\
color:light-dark(#16211a,#f0ead8)}
header .sp{flex:1}
header a.n{font-weight:600;font-size:15.5px;color:light-dark(#16211a,#e4e4d4)}
header a.n:hover,header a.n[aria-current]{text-decoration:underline;text-underline-offset:4px}
.newb{background:var(--ac);color:var(--onac);font-weight:700;font-size:16px;\
padding:10px 18px;border-radius:3px;box-shadow:var(--sh);transition:translate .15s;border:0}
.newb:hover{translate:0 -2px}
.desk{display:grid;grid-template-columns:minmax(0,1.62fr) minmax(0,1fr);gap:30px;\
align-items:start}
.fold{position:relative;margin-top:34px;display:block}
.fold .tab{position:absolute;top:-29px;left:20px;height:32px;padding:6px 20px 0;\
background:var(--fo);border-radius:9px 9px 0 0;font:700 14px/1.4 "Courier Prime",monospace;\
color:var(--fi);box-shadow:inset 0 1px 0 rgb(255 255 255/.28)}
.fold .bk{background:linear-gradient(var(--fo),var(--fo2));border-radius:4px 10px 6px 6px;\
padding:16px 18px 18px;box-shadow:var(--sh),inset 0 1px 0 rgb(255 255 255/.28);display:block}
.sheet{background:var(--pa);padding:24px 28px 22px;box-shadow:0 1px 3px rgb(0 0 0/.28);\
position:relative;transition:translate .25s,rotate .25s}
.big .sheet{rotate:-.6deg;min-height:338px}
.big:hover .sheet{rotate:0deg;translate:0 -5px}
.big .under{position:absolute;inset:22px 14px 20px 26px;background:light-dark(#eeece3,#242824);\
rotate:1.3deg;box-shadow:0 1px 3px rgb(0 0 0/.25)}
.clip{position:absolute;top:-17px;right:42px;z-index:2}
.big h2{font-size:clamp(25px,3.3cqw,35px);line-height:1.12;font-weight:700;\
letter-spacing:-.012em;margin:8px 0 12px}
.big p.s{font-size:17.5px}
.slip{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.slip span{font:700 13.5px/1 "Courier Prime",monospace;padding:7px 10px;\
border:1px solid var(--ln);background:light-dark(#f1efe6,#353a35)}
.tray{display:grid;gap:14px}.tray.first{margin-top:6px}
.card{background:var(--pa);box-shadow:var(--sh);position:relative;padding:15px 18px;\
border-radius:2px;display:block}
.blank{background:linear-gradient(transparent 49px,light-dark(#e5837a,#8d4640) 49px 50.5px,\
transparent 50.5px),repeating-linear-gradient(transparent 0 27px,\
light-dark(#cfdbe4,#3a4349) 27px 28px) 0 51px,var(--pa);padding:13px 18px 16px;rotate:.9deg;\
transition:rotate .2s,translate .2s}
.blank:hover{rotate:0deg;translate:0 -3px}
.blank .ttl{font-weight:700;font-size:22px;display:flex;align-items:center;gap:9px;\
color:var(--ac);line-height:26px}
.blank .ph{font:400 16px/28px "Courier Prime",monospace;color:var(--mu);margin-top:13px}
.blank .ph.last{margin:0}
.dep{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px}
.dep a{font:700 14px/1.2 "Courier Prime",monospace;text-align:center;padding:10px 4px;\
background:var(--fo);color:var(--fi);border-radius:7px 7px 0 0;\
box-shadow:inset 0 1px 0 rgb(255 255 255/.3),0 2px 5px rgb(0 0 0/.2)}
.dep a:hover{background:var(--ac);color:var(--onac)}
.card h3{font-size:18px;line-height:1.22;font-weight:700}
.bar{height:8px;background:light-dark(#e2e1d7,#1c201c);margin:10px 0 6px}
.bar i{display:block;height:100%;background:var(--ac)}
.stamp{display:inline-flex;align-items:center;gap:6px;font:700 15px/1 "Courier Prime",monospace;\
color:var(--vc);border:2.5px solid var(--vc);border-radius:4px;padding:6px 9px 5px;\
rotate:-4deg;outline:1px solid var(--vc);outline-offset:2px;white-space:nowrap}
.v-confirmed{--vc:light-dark(#1d6b43,#83cfa4)}
.v-partly_true{--vc:light-dark(#87580a,#e4bb63)}
.v-outdated{--vc:light-dark(#41509c,#a9b5f2)}
.v-unverified{--vc:light-dark(#555b53,#b5b6a8)}
.v-wrong{--vc:light-dark(#b02a20,#ff9585)}
.three{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px;margin-top:6px}
.three .fold{height:calc(100% - 34px)}
.three .bk{padding:10px 11px 13px;height:100%}
.three .sheet{padding:17px 18px;min-height:206px;margin-top:-4px;height:100%;display:flex;\
flex-direction:column}
.three .sheet>:last-child{margin-top:auto;padding-top:11px}
.three .fold:hover .sheet{translate:0 -9px}
.three h3{font-size:20px;line-height:1.16;font-weight:700;margin-bottom:7px}
.three p{font-size:15.5px;line-height:1.4}
.three .meta{margin-top:10px;font-size:13px}
.clamp{display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}
.ct{display:flex;flex-wrap:wrap;gap:5px 13px;margin-top:11px;\
font:700 13.5px/1.2 "Courier Prime",monospace}
.ct span{color:var(--vc);display:inline-flex;gap:4px;align-items:center}
.st{font:700 13px/1 "Courier Prime",monospace;border:1.5px solid currentColor;padding:3px 6px 2px;\
display:inline-block;margin-right:6px}
.st.failed{color:var(--bad)}
.st.partial{color:light-dark(#87580a,#e4bb63)}
.drawer{overflow:clip;margin-top:38px;background:light-dark(#5f4a33,#2a1f14);border-radius:8px;\
padding:18px 18px 0;box-shadow:inset 0 8px 22px rgb(0 0 0/.42),0 2px 0 light-dark(#a98a63,#4a3826)}
.dh{display:flex;gap:10px;align-items:center;color:#f3e8d2;margin-bottom:12px;flex-wrap:wrap}
.dh h2{font-weight:700;font-size:21px;flex:1;min-width:8rem}
.dh input,.dh select,.dh button{background:rgb(0 0 0/.28);color:#f3e8d2;\
border:1px solid rgb(255 255 255/.4);border-radius:3px;padding:5px 10px;font-size:14.5px;\
font-weight:600;color-scheme:dark}
.dh input[type=search]{width:170px;font-weight:400}
.dh button{background:#f3e8d2;color:#2c2114}
.dh a{font-size:14.5px;text-decoration:underline;text-underline-offset:3px}
.dh .filters{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.fl{position:relative;display:block;margin-top:22px;min-height:56px}
.fl:nth-child(6n+2){--x:1.6%}.fl:nth-child(6n+3){--x:16%}.fl:nth-child(6n+4){--x:30.4%}
.fl:nth-child(6n+5){--x:44.8%}.fl:nth-child(6n+6){--x:59.2%}.fl:nth-child(6n+7){--x:73.6%}
.fl .t{position:absolute;top:-21px;left:var(--x);width:124px;height:25px;background:var(--fo);\
border-radius:8px 8px 0 0;font:700 13px/25px "Courier Prime",monospace;text-align:center;\
color:var(--fi);transition:translate .18s}
.fl .b{position:relative;padding:11px 18px 25px;background:linear-gradient(var(--fo),var(--fo2));\
border-radius:5px 5px 0 0;display:flex;gap:6px 16px;align-items:baseline;flex-wrap:wrap;\
box-shadow:0 -3px 9px rgb(0 0 0/.25),inset 0 1px 0 rgb(255 255 255/.28);color:var(--fi);\
transition:translate .18s;margin-bottom:-14px}
.fl:hover .b,.fl:hover .t{translate:0 -9px}
.fl .b>a{font-weight:700;font-size:17.5px;flex:1;min-width:12rem}
.fl .b>a:hover{text-decoration:underline;text-underline-offset:3px}
.fl .b i{font:400 13.5px/1.3 "Courier Prime",monospace;font-style:normal}
.fl .b form{margin:0}
.fl .b button{background:none;border:1px solid currentColor;border-radius:3px;padding:2px 9px;\
font-size:13.5px;font-weight:600;color:var(--fi)}
.fl .b button:hover{background:var(--fi);color:var(--fo2)}
.fl .b>a .busy{margin-right:8px}
.fl .busy{font:700 13.5px/1.3 "Courier Prime",monospace}
.drawer>p.none{color:#f3e8d2;padding:6px 0 24px}
.rp{max-width:900px;margin:0 auto}
.rp .sheet{padding:38px clamp(20px,5cqw,56px) 40px}
.rp h1{font-size:clamp(28px,4.2cqw,43px);line-height:1.08;font-weight:700;\
letter-spacing:-.016em;margin:10px 0 16px}
.rp .lead{font-size:20px;line-height:1.48}
.rp h2{font-size:25px;font-weight:700;margin:34px 0 14px;display:flex;align-items:center;gap:14px}
.rp h2::after{content:"";flex:1;border-top:2px dashed var(--ln)}
.rp h3{font-size:19px;font-weight:600;line-height:1.3}
.rp .sheet p{margin-bottom:9px}
.rp .sheet pre{white-space:pre-wrap;word-break:break-word;background:light-dark(#f1efe6,#353a35);\
padding:12px 14px;margin:0 0 10px}
.rp .sheet a.lk{text-decoration:underline;text-underline-offset:3px;color:var(--ac)}
.rp ul.plain{list-style:disc;padding-left:1.3rem;margin-bottom:9px}
.ex{display:grid;grid-template-columns:54px 1fr;gap:16px;padding:15px 0;\
border-bottom:1px solid var(--ln)}
.ex .no{font:700 25px/42px "Courier Prime",monospace;width:46px;height:46px;\
border:2px solid var(--ac);color:var(--ac);text-align:center;border-radius:50%}
.ex p{color:var(--mu);margin:4px 0 0}
.ex .meta{margin-top:6px}
.tags{display:flex;flex-wrap:wrap;gap:7px;margin-top:9px}
.tags a{font:400 13px/1.2 "Courier Prime",monospace;background:light-dark(#f2ead6,#3b3a2c);\
padding:6px 11px 5px 20px;clip-path:polygon(9px 0,100% 0,100% 100%,9px 100%,0 50%);\
position:relative}
.tags a:hover{background:var(--fo);color:var(--fi)}
.tags a::before{content:"";position:absolute;left:9px;top:50%;width:5px;height:5px;\
border-radius:50%;background:var(--mu);translate:0 -50%}
.tags .nolink{font:400 13px/1.2 "Courier Prime",monospace;color:var(--mu);padding:6px 0}
.note,.notice{background:light-dark(#f7e58c,#5a5125);color:light-dark(#2d2808,#f6efcd);\
padding:14px 18px;box-shadow:var(--sh);margin:8px 0 14px}
.rp .note{rotate:-.7deg;padding:18px 20px}
.note h3{font-weight:700;font-size:17px}
.note h3+p{margin-bottom:10px}
.notice.bad{background:light-dark(#f6d3cf,#4e2420);color:light-dark(#4d130d,#ffd9d3)}
.notice ul{margin:6px 0 0 1.2rem;list-style:disc}
.thumbs{display:flex;flex-wrap:wrap;gap:12px;margin:8px 0}
.thumbs img{max-width:12rem;max-height:9rem;border:1px solid var(--ln)}
.hint{color:var(--mu)}
.cl{display:grid;grid-template-columns:1fr 168px;gap:20px;padding:20px 0;\
border-bottom:1px solid var(--ln);align-items:start}
.cl h3{font-size:21px;line-height:1.24;font-weight:700}
.cl p{margin-top:6px;font-size:17px}
.cl .stamp{justify-self:end;margin-top:5px}
.cl:nth-child(even) .stamp{rotate:3deg}
.rp .wu h1{font-size:25px;margin:18px 0 8px}
.rp .wu h2{font-size:21px;margin:18px 0 6px;display:block}
.rp .wu h2::after{display:none}
.wu h3{font-size:19px;font-weight:700;margin:14px 0 4px}
.wu p{margin-bottom:9px}
.wu ul,.wu ol{margin:0 0 9px 1.3rem;list-style:disc}
.wu ol{list-style:decimal}
.followup{border-top:2px dashed var(--ln);margin-top:30px}
.followup blockquote{border-left:3px solid var(--ac);padding:2px 0 2px 14px;margin:8px 0 12px;\
white-space:pre-wrap;color:var(--mu)}
.sheet textarea,.cp textarea{display:block;width:100%;border:0;resize:vertical;\
background:repeating-linear-gradient(transparent 0 29px,light-dark(#cfdbe4,#3a4349) 29px 30px);\
font:400 17px/30px "Courier Prime",monospace;padding:0 2px;color:var(--fg)}
.btn,.sheet button[type=submit],.sheet button.btn{background:var(--ac);color:var(--onac);\
border:0;border-radius:3px;font-weight:700;font-size:16px;padding:11px 20px;margin-top:10px}
.btn:hover,.sheet button[type=submit]:hover{filter:brightness(1.1)}
.sheet input[type=text],.sheet input[type=search],.sheet select,.sheet input[type=file]{\
background:light-dark(#fff,#1d211d);border:1px solid light-dark(#8a8f84,#7c8276);\
border-radius:3px;padding:6px 10px;max-width:100%}
.sheet fieldset{border:1px solid var(--ln);margin:0 0 20px;padding:10px 16px 14px}
.sheet legend{font-weight:700;font-size:19px;padding:0 8px}
.intro,.help{color:var(--mu);font-size:15px}
.field{display:grid;grid-template-columns:14rem 1fr;gap:3px 14px;align-items:center;margin:10px 0}
.field label{font-weight:600}
.field .help,.field .err{grid-column:2;margin:0}
.err{color:var(--bad);font-weight:600}
.field.bad input,.field.bad select{border-color:var(--bad);border-width:2px}
.ctx{display:grid;grid-template-columns:10rem 1fr;gap:6px;margin:6px 0}
.banner{padding:12px 16px;margin:0 0 18px;border:2px solid var(--ln);font-weight:600}
.banner.bad{border-color:var(--bad);color:var(--bad)}
.banner.ok{border-color:var(--ok);color:var(--ok)}
.step{border:1px solid var(--ln);margin:0 0 16px;padding:12px 16px}
.step h2{font-size:20px;margin:0 0 6px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.step h2::after{display:none}
.pill{font:700 12.5px/1 "Courier Prime",monospace;padding:4px 8px 3px;border:1.5px solid \
currentColor;border-radius:3px}
.pill.ok{color:var(--ok)}
.pill.todo{color:light-dark(#87580a,#e4bb63)}
.step form{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0 0}
.step label{display:flex;gap:6px;align-items:center}
ul.files{margin:4px 0 4px 1.2rem;list-style:disc}
ul.files .bad{color:var(--bad)}
.step a,.help a{text-decoration:underline;text-underline-offset:3px;color:var(--ac)}
.sheet code{background:light-dark(#f1efe6,#353a35);padding:0 4px}
.cp{max-width:720px;margin:26px auto 0;position:relative}
.cp .card{padding:20px 26px 24px;background:linear-gradient(transparent 69px,\
light-dark(#e5837a,#8d4640) 69px 71px,transparent 71px),var(--pa)}
.cp .card::before,.cp .card::after{content:"";position:absolute;inset:0;\
background:light-dark(#f3f1e8,#242824);z-index:-1;rotate:1.6deg;box-shadow:var(--sh)}
.cp .card::after{rotate:-1.2deg}
.cp h1{font-size:31px;line-height:40px;font-weight:700}
.cp textarea{min-height:240px;margin-top:24px}
.dps{display:flex;gap:10px;padding-left:24px;align-items:end}
.dps label{border:0;background:var(--fo2);color:var(--fi);border-radius:9px 9px 0 0;\
padding:11px 20px 12px;font:700 15px/1.2 "Courier Prime",monospace;\
box-shadow:inset 0 1px 0 rgb(255 255 255/.28);cursor:pointer;position:relative}
.dps input{position:absolute;opacity:0;inset:0;margin:0;cursor:pointer}
.dps label:has(input:checked){background:var(--ac);color:var(--onac);padding-bottom:17px}
.dps label:has(input:focus-visible){outline:2px solid var(--fg);outline-offset:2px}
.ft{display:flex;align-items:center;gap:16px;margin-top:14px;flex-wrap:wrap}
.ft .msg{font-weight:700;flex:1;min-height:1.4em;color:var(--bad)}
.ft .btn{margin-top:0}
#files{margin:8px 0 0;padding:0;font-size:14px;color:var(--mu)}
#files button{border:0;background:none;color:var(--ac);padding:0 6px;text-decoration:underline}
#box.over{outline:2px dashed var(--ac)}
.empty{max-width:560px;margin:20px auto 0}
.empty h2{font-size:26px;font-weight:700;color:var(--ac);margin-bottom:6px}
.empty p{font:400 16px/28px "Courier Prime",monospace;color:var(--mu)}
.notes{margin:0 0 18px}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
@container(max-width:760px){
.desk,.three,.cl{grid-template-columns:1fr}
.cl .stamp{justify-self:start}
.fl .b i.f{display:none}
.ex{grid-template-columns:1fr}
.field{grid-template-columns:1fr}.field .help,.field .err{grid-column:1}
.ctx{grid-template-columns:1fr}
.dps{padding-left:0;flex-wrap:wrap}
}
"""


@functools.cache
def style() -> str:
    """Fonts and look in one string; pages hash exactly this plus their own extra rules."""
    return font_css() + STYLE


def chrome(current: str = "") -> str:
    """The header every page has: the way back to the overview, Settings, Setup and the button
    that starts a new investigation. `current` is one of overview, settings, setup, capture."""

    def link(name: str, href: str, label: str) -> str:
        mark = ' aria-current="page"' if current == name else ""
        return f'<a class="n" href="{href}"{mark}>{label}</a>'

    return (
        '<header><a class="logo" href="/">Investigate</a><span class="sp"></span>'
        f"{link('overview', '/', 'Übersicht')}{link('settings', '/settings', 'Einstellungen')}"
        f"{link('setup', '/setup', 'Einrichtung')}"
        f'<a class="newb" href="/capture">{_PLUS} Neue Recherche</a></header>'
    )


def depth_buttons() -> str:
    """Quick, Standard and Deep, each opening capture with that Depth chosen."""
    return "".join(
        f'<a href="/capture?depth={d}">{DEPTH_LABELS[d]}<br>{m} Min.</a>'
        for d, m in DEPTH_MINUTES.items()
    )


def sheet(tab: str, inner: str, *, clip: bool = False) -> str:
    """A paper sheet in a folder with a tab; the outer element of every text page."""
    paper = CLIP if clip else ""
    return (
        f'<div class="fold"><span class="tab">{escape(tab)}</span><div class="bk">'
        f'<div class="sheet">{paper}{inner}</div></div></div>'
    )


CLIP = (
    '<svg class="clip" width="26" height="62" viewBox="0 0 26 62" fill="none" stroke="#6f7a82" '
    'stroke-width="3" stroke-linecap="round" aria-hidden="true"><path d="M20 16v30a7 7 0 0 1-14 '
    '0V12a5 5 0 0 1 10 0v32a2 2 0 0 1-4 0V18"/></svg>'
)


APP_NAME = "Investigate"
MANIFEST_PATH = "/manifest.webmanifest"
# Every page's head: icons and the manifest that lets Edge install the page as an app. Absolute
# paths, because a Report is served under /runs/<id>/.
APP_LINKS = (
    '<link rel="icon" href="/favicon.ico" sizes="32x32">'
    '<link rel="icon" type="image/png" href="/icons/icon-32.png" sizes="32x32">'
    '<link rel="icon" type="image/png" href="/icons/icon-192.png" sizes="192x192">'
    '<link rel="apple-touch-icon" href="/icons/apple-touch-icon.png">'
    f'<link rel="manifest" href="{MANIFEST_PATH}">'
    '<meta name="theme-color" content="#23508a">'
    f'<meta name="application-name" content="{APP_NAME}">'
)


def manifest() -> dict:
    return {
        "name": APP_NAME,
        "short_name": APP_NAME,
        "id": "/",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#122019",
        "theme_color": "#23508a",
        "icons": [
            {"src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {
                "src": "/icons/icon-maskable-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
    }


def document(
    title: str,
    body: str,
    *,
    head: str = "",
    extra_css: str = "",
    nav: str = "",
    lang: str = "de",
) -> str:
    """A whole page. `nav` is the header (`chrome(...)`) or a marker the server fills in."""
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"{APP_LINKS}{head}<title>{escape(title)}</title><style>{style()}{extra_css}</style></head>"
        f'<body><div class="pg">{nav}{body}</div></body></html>'
    )
