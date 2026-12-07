import os
import shutil

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from werkzeug.utils import secure_filename

from config import ALLOWED_EXTENSIONS, SESSION_VERSION, UPLOAD_FOLDER

templates = Jinja2Templates(directory="templates")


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


def render_template(request, name, **context):
    messages = request.session.pop("_flashes", [])

    # A login from before a restart is no longer valid
    if not is_logged_in(request):
        request.session.clear()

    def get_flashed_messages(with_categories=False):
        if with_categories:
            return messages
        return [message for category, message in messages]

    def url_for(endpoint, **values):
        # Flask templates say filename=..., FastAPI calls it path=...
        if "filename" in values:
            values["path"] = values.pop("filename")
        return request.app.url_path_for(endpoint, **values)

    context["session"] = request.session
    context["url_for"] = url_for
    context["get_flashed_messages"] = get_flashed_messages
    return templates.TemplateResponse(request=request, name=name, context=context)