"""How Content Studio pays for Claude: the user's own Anthropic API key, or their own Claude
sign-in (one or more accounts).

- API key: kept in Windows Credential Manager (keyring), never in settings.json or logs. It is
  put only into the environment of the `claude` process of a run.
- Sign-in: each account is its own Claude Code config folder (CLAUDE_CONFIG_DIR). "default" is
  the normal ~/.claude login. The user picks the account; the app never rotates accounts by
  itself to get around usage limits.
The Gemini API key (for the voice-over) is kept the same way (gemini_*).
Settings keys: ai_mode ("key" | "signin"), ai_account (account id), ai_accounts
([{id, name}]), ai_key_fallback (bool: use the key when the sign-in can't run a job).
"""
import json
import os
import re
import subprocess
from pathlib import Path

from .common import CLAUDE, DATA, NO_WINDOW, SETTINGS, child_env, run, save_settings

KEYRING_SERVICE = "ShortsStudio"
KEYRING_USER = "anthropic_api_key"
ACCOUNTS_DIR = DATA / "accounts"
DEFAULT_ID = "default"


# ---------------------------------------------------------------- API key

def _keyring():
    import keyring
    return keyring


def get_key():
    try:
        return _keyring().get_password(KEYRING_SERVICE, KEYRING_USER) or ""
    except Exception:
        return ""


def set_key(key):
    key = (key or "").strip()
    if key and not re.fullmatch(r"sk-ant-[A-Za-z0-9_\-]{20,}", key):
        raise ValueError("That doesn't look like an Anthropic API key (it starts with sk-ant-).")
    kr = _keyring()
    if key:
        kr.set_password(KEYRING_SERVICE, KEYRING_USER, key)
    else:
        try:
            kr.delete_password(KEYRING_SERVICE, KEYRING_USER)
        except Exception:
            pass
    return key_info()


def key_info():
    k = get_key()
    return {"set": bool(k), "hint": f"sk-ant-…{k[-4:]}" if k else ""}


def test_key(key=None):
    """Checks the key with a free call (lists models). {ok, error}"""
    key = (key or get_key()).strip()
    if not key:
        return {"ok": False, "error": "No API key saved."}
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=key, max_retries=1, timeout=20)
        client.models.list(limit=1)
        return {"ok": True}
    except Exception as e:
        name = type(e).__name__
        if name == "AuthenticationError":
            return {"ok": False, "error": "Anthropic didn't accept this key. Check it in the Anthropic Console."}
        if name == "PermissionDeniedError":
            return {"ok": False, "error": "This key isn't allowed to use the API (check its workspace)."}
        if name in ("APIConnectionError", "APITimeoutError"):
            return {"ok": False, "error": "Couldn't reach Anthropic. Check the internet connection."}
        return {"ok": False, "error": f"{name}: {e}"}


# ---------------------------------------------------------------- Gemini API key (voice-over)
GEMINI_USER = "gemini_api_key"


def get_gemini_key():
    try:
        return _keyring().get_password(KEYRING_SERVICE, GEMINI_USER) or ""
    except Exception:
        return ""


def set_gemini_key(key):
    # Lenient on purpose: Google's key formats change (AIza…, newer ones with dots). Strip what a copy often brings
    # along (quotes, "GEMINI_API_KEY=", spaces, line breaks); the Test button is the real check.
    key = re.sub(r"\s+", "", key or "").strip("\"'`")
    key = re.sub(r"^(?:export)?[A-Z_]*API_KEY[=:]", "", key).strip("\"'`")
    if key and not re.fullmatch(r"[\x21-\x7e]{20,300}", key):
        raise ValueError("That doesn't look like a Gemini API key: it should be one long piece of text with no spaces "
                         "(aistudio.google.com/api-keys → copy the key).")
    kr = _keyring()
    if key:
        kr.set_password(KEYRING_SERVICE, GEMINI_USER, key)
    else:
        try:
            kr.delete_password(KEYRING_SERVICE, GEMINI_USER)
        except Exception:
            pass
    return gemini_info()


def gemini_info():
    k = get_gemini_key()
    return {"set": bool(k), "hint": f"…{k[-4:]}" if k else ""}


# ---------------------------------------------------------------- sign-in accounts

def accounts():
    """[{id, name, dir}] with the default ~/.claude login first."""
    out = [{"id": DEFAULT_ID, "name": "Claude Code login", "dir": None}]
    for a in SETTINGS.get("ai_accounts") or []:
        if a.get("id") and a["id"] != DEFAULT_ID:
            out.append({"id": a["id"], "name": a.get("name") or a["id"], "dir": str(ACCOUNTS_DIR / a["id"])})
    return out


def account(acc_id=None):
    acc_id = acc_id or SETTINGS.get("ai_account") or DEFAULT_ID
    return next((a for a in accounts() if a["id"] == acc_id), accounts()[0])


def _status_env(acc):
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    env.pop("CLAUDE_CONFIG_DIR", None)
    if acc.get("dir"):
        env["CLAUDE_CONFIG_DIR"] = acc["dir"]
    return env


def auth_status(acc_id=None):
    """`claude auth status` for one account: {logged_in, email, plan, expires, error}"""
    acc = account(acc_id)
    if not Path(CLAUDE).exists():
        return {"logged_in": False, "error": "Claude Code isn't installed."}
    try:
        r = run([CLAUDE, "auth", "status"], timeout=30, env=_status_env(acc))
        d = json.loads(r.stdout[r.stdout.find("{"):])
    except Exception as e:
        cred = Path(acc["dir"]) if acc.get("dir") else Path.home() / ".claude"
        return {"logged_in": (cred / ".credentials.json").exists(), "error": f"Couldn't read the login ({e})."}
    return {"logged_in": bool(d.get("loggedIn")), "email": d.get("email") or "",
            "plan": d.get("subscriptionType") or "", "org": d.get("orgName") or "",
            "method": d.get("authMethod") or "", "expires": d.get("loginExpiresAt")}


def add_account(name):
    name = (name or "").strip()[:40] or "Account"
    used = {a["id"] for a in accounts()}
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "account"
    acc_id, n = base, 2
    while acc_id in used:
        acc_id, n = f"{base}-{n}", n + 1
    SETTINGS.setdefault("ai_accounts", []).append({"id": acc_id, "name": name})
    save_settings(SETTINGS)
    (ACCOUNTS_DIR / acc_id).mkdir(parents=True, exist_ok=True)
    return acc_id


def remove_account(acc_id):
    if acc_id == DEFAULT_ID:
        raise ValueError("The Claude Code login can't be removed here.")
    acc = account(acc_id)
    if acc["id"] != acc_id:
        return
    try:
        run([CLAUDE, "auth", "logout"], timeout=30, env=_status_env(acc))
    except Exception:
        pass
    SETTINGS["ai_accounts"] = [a for a in SETTINGS.get("ai_accounts") or [] if a.get("id") != acc_id]
    if SETTINGS.get("ai_account") == acc_id:
        SETTINGS["ai_account"] = DEFAULT_ID
    save_settings(SETTINGS)


def login(acc_id):
    """Opens a console window with `claude auth login` for that account (the browser opens
    from there; if Claude asks for a code, the user pastes it into that window)."""
    acc = account(acc_id)
    subprocess.Popen([CLAUDE, "auth", "login", "--claudeai"], env=_status_env(acc),
                     creationflags=subprocess.CREATE_NEW_CONSOLE)


# ---------------------------------------------------------------- what a run uses

def mode():
    return SETTINGS.get("ai_mode") or ("signin" if not get_key() else "key")


def run_env(use=None, acc_id=None):
    """Environment for the `claude` process of a run, plus a label for the job card.
    use: "key" or "signin" (default: the setting)."""
    use = use or mode()
    env = child_env()
    g = get_gemini_key()
    if g:
        env["GEMINI_API_KEY"] = g   # for pipeline/tts_gemini.py, only inside this run
    env.pop("CLAUDE_CONFIG_DIR", None)
    if use == "key":
        k = get_key()
        if not k:
            raise RuntimeError("No API key saved. Add one in Settings → AI, or switch to your Claude sign-in.")
        env["ANTHROPIC_API_KEY"] = k
        return env, {"mode": "key", "label": "API key"}
    env.pop("ANTHROPIC_API_KEY", None)
    acc = account(acc_id)
    if acc.get("dir"):
        env["CLAUDE_CONFIG_DIR"] = acc["dir"]
    return env, {"mode": "signin", "account": acc["id"], "label": acc["name"]}


def status():
    return {"mode": mode(), "key": key_info(), "account": account()["id"],
            "accounts": [{**{k: v for k, v in a.items() if k != "dir"}} for a in accounts()],
            "fallback": bool(SETTINGS.get("ai_key_fallback")), "claude_found": Path(CLAUDE).exists()}
