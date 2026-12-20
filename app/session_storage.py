
import json
import pickle
import shutil
import tempfile
import uuid
from datetime import datetime, timedelta
from pathlib import Path


SESSION_ROOT = Path(tempfile.gettempdir()) / "bi_agent_ai_sessions"
SESSION_DURATION = timedelta(hours=4)


def get_or_create_session_id():
    import streamlit as st

    session_id = st.query_params.get("sid")

    try:
        session_id = str(uuid.UUID(session_id))
    except (ValueError, TypeError, AttributeError):
        session_id = str(uuid.uuid4())
        st.query_params["sid"] = session_id

    return session_id


def get_session_dir(session_id):
    session_id = str(uuid.UUID(session_id))
    return SESSION_ROOT / session_id


def save_session(session_id, data):
    session_dir = get_session_dir(session_id)
    session_dir.mkdir(parents=True, exist_ok=True)

    session_data = {
        **data,
        "last_activity": datetime.now().isoformat()
    }

    temporary_file = session_dir / "session.tmp"
    final_file = session_dir / "session.pkl"

    with open(temporary_file, "wb") as file:
        pickle.dump(session_data, file)

    temporary_file.replace(final_file)


def load_session(session_id):
    session_file = get_session_dir(session_id) / "session.pkl"

    if not session_file.exists():
        return None

    with open(session_file, "rb") as file:
        data = pickle.load(file)

    last_activity = datetime.fromisoformat(data["last_activity"])

    if datetime.now() - last_activity > SESSION_DURATION:
        clear_session(session_id)
        return None

    return data


def clear_session(session_id):
    session_dir = get_session_dir(session_id)

    if session_dir.exists():
        shutil.rmtree(session_dir)


def cleanup_expired_sessions():
    if not SESSION_ROOT.exists():
        return

    for session_dir in SESSION_ROOT.iterdir():
        if not session_dir.is_dir():
            continue

        try:
            session_file = session_dir / "session.pkl"

            if not session_file.exists():
                shutil.rmtree(session_dir)
                continue

            with open(session_file, "rb") as file:
                data = pickle.load(file)

            last_activity = datetime.fromisoformat(data["last_activity"])

            if datetime.now() - last_activity > SESSION_DURATION:
                shutil.rmtree(session_dir)

        except Exception:
            shutil.rmtree(session_dir)
