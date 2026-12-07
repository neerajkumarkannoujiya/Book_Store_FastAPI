import os
import shutil

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from jinja2 import pass_context
from werkzeug.utils import secure_filename

from config import ALLOWED_EXTENSIONS, SESSION_VERSION, UPLOAD_FOLDER

templates = Jinja2Templates(directory="templates")

@pass_context
def get_flashed_messages(context, with_categories=False):
    request = context["request"]
    messages = request.session.pop("_flashes", [])
    if with_categories:
        return messages
    return [message for category, message in messages]


templates.env.globals["get_flashed_messages"] = get_flashed_messages


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def is_logged_in(request):
    return (
        "user_id" in request.session
        and request.session.get("session_version") == SESSION_VERSION
    )


def flash(request, message, category="message"):
    request.session.setdefault("_flashes", []).append([category, message])


def go_to_login(request, message="Please login first."):
    request.session.clear()
    flash(request, message, "warning")
    return RedirectResponse("/login", status_code=302)


def save_image(image):
    image_name = secure_filename(image.filename)
    with open(os.path.join(UPLOAD_FOLDER, image_name), "wb") as f:
        shutil.copyfileobj(image.file, f)
    return image_name
