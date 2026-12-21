"""Autenticacion: login (Argon2id), activacion de cuentas registradas y TOTP para administradores."""
from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from politem.api.deps import db, flash, ip_cliente, redir, render, usuario, verificar_csrf
from politem.application import activacion, auditar
from politem.config import get_settings
from politem.infrastructure.db.models import Custodio
from politem.infrastructure.security import limitador, passwords, totp

router = APIRouter(tags=["auth"])
GENERICO = "Credenciales inválidas."


def _abrir_sesion(request: Request, c: Custodio) -> None:
    request.session.clear()  # evita fijacion de sesion
    request.session["u"] = {"id": c.id, "ident": c.identificacion, "rol": c.rol, "nombre": c.nombre, "mfa": True}


@router.get("/login")
def login_form(request: Request):
    if usuario(request):
        return redir("/")
    return render(request, "login.html")


@router.post("/login", dependencies=[Depends(verificar_csrf)])
def login(request: Request, identificacion: str = Form(...), clave: str = Form(...), s: Session = Depends(db)):
    ip, ident = ip_cliente(request), identificacion.strip()
    llave = f"{ip}|{ident}"
    actor = auditar.Actor(None, ident[:64], "", ip)
    if limitador.bloqueado(llave):
        auditar.registrar(s, actor, "login_bloqueado", "login")
        s.commit()
        flash(request, f"Demasiados intentos. Intente de nuevo en {get_settings().login_bloqueo_min} minutos.", "error")
        return render(request, "login.html", 429)
    c = s.scalar(select(Custodio).where(Custodio.identificacion == ident))
    ok = passwords.verificar(c.password_hash if c else None, clave) and bool(c and c.activo)
    if not ok:
        limitador.registrar_fallo(llave)
        auditar.registrar(s, actor, "login_fallido", "login")
        s.commit()
        flash(request, GENERICO, "error")
        return render(request, "login.html", 401)
    limitador.limpiar(llave)
    if c.password_hash and passwords.necesita_rehash(c.password_hash):
        c.password_hash = passwords.hashear(clave)
    if c.rol == "admin":  # segundo factor obligatorio
        request.session.clear()
        request.session["pre_mfa"] = c.id
        auditar.registrar(s, auditar.Actor(c.id, c.identificacion, c.rol, ip), "login_paso1", "login")
        return redir("/mfa" if c.totp_confirmado else "/mfa/configurar")
    _abrir_sesion(request, c)
    auditar.registrar(s, auditar.Actor(c.id, c.identificacion, c.rol, ip), "login_ok", "login")
    return redir("/")


def _pre(request: Request, s: Session) -> Custodio | None:
    uid = request.session.get("pre_mfa")
    return s.get(Custodio, uid) if uid else None


@router.get("/mfa")
def mfa_form(request: Request, s: Session = Depends(db)):
    if not _pre(request, s):
        return redir("/login")
    return render(request, "mfa.html")


@router.post("/mfa", dependencies=[Depends(verificar_csrf)])
def mfa(request: Request, codigo: str = Form(...), s: Session = Depends(db)):
    c = _pre(request, s)
    if not c or not c.totp_secret:
        return redir("/login")
    ip, llave = ip_cliente(request), f"mfa|{c.id}"
    act = auditar.Actor(c.id, c.identificacion, c.rol, ip)
    if limitador.bloqueado(llave) or not totp.verificar(c.totp_secret, codigo):
        limitador.registrar_fallo(llave)
        auditar.registrar(s, act, "mfa_fallido", "login")
        s.commit()
        flash(request, "Código incorrecto.", "error")
        return render(request, "mfa.html", 401)
    limitador.limpiar(llave)
    _abrir_sesion(request, c)
    auditar.registrar(s, act, "login_ok", "login", {"mfa": True})
    return redir("/")


@router.get("/mfa/configurar")
def mfa_config_form(request: Request, s: Session = Depends(db)):
    c = _pre(request, s)
    if not c or c.totp_confirmado:
        return redir("/login")
    if not c.totp_secret:
        c.totp_secret = totp.nuevo_secreto()
        s.commit()
    return render(request, "mfa_config.html", qr=totp.qr_svg_data_uri(totp.uri(c.totp_secret, c.identificacion)),
                  secreto=c.totp_secret)


@router.post("/mfa/configurar", dependencies=[Depends(verificar_csrf)])
def mfa_config(request: Request, codigo: str = Form(...), s: Session = Depends(db)):
    c = _pre(request, s)
    if not c or not c.totp_secret:
        return redir("/login")
    if not totp.verificar(c.totp_secret, codigo):
        flash(request, "Código incorrecto; verifique la hora de su teléfono.", "error")
        return redir("/mfa/configurar")
    c.totp_confirmado = True
    auditar.registrar(s, auditar.Actor(c.id, c.identificacion, c.rol, ip_cliente(request)), "mfa_configurado", "login")
    _abrir_sesion(request, c)
    return redir("/")


@router.get("/activar")
def activar_form(request: Request):
    return render(request, "activar.html")


@router.post("/activar", dependencies=[Depends(verificar_csrf)])
def activar(request: Request, identificacion: str = Form(...), codigo: str = Form(...), clave: str = Form(...),
            clave2: str = Form(...), s: Session = Depends(db)):
    if clave != clave2:
        flash(request, "Las contraseñas no coinciden.", "error")
        return render(request, "activar.html", 400)
    llave = f"act|{ip_cliente(request)}"
    if limitador.bloqueado(llave):
        flash(request, "Demasiados intentos. Intente más tarde.", "error")
        return render(request, "activar.html", 429)
    try:
        activacion.activar(s, identificacion, codigo, clave, ip_cliente(request))
    except activacion.ActivacionError as e:
        s.commit()
        limitador.registrar_fallo(llave)
        flash(request, str(e), "error")
        return render(request, "activar.html", 400)
    flash(request, "Cuenta activada. Ya puede iniciar sesión.")
    return redir("/login")


@router.post("/logout", dependencies=[Depends(verificar_csrf)])
def logout(request: Request, s: Session = Depends(db)):
    u = usuario(request)
    if u:
        auditar.registrar(s, auditar.Actor(u["id"], u["ident"], u["rol"], ip_cliente(request)), "logout", "login")
    request.session.clear()
    return redir("/login")
