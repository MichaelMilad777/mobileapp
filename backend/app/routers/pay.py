"""Public page the payment gateway sends the customer back to (v2's APP_PAYMENT_RETURN_URL).

It is only a message: the subscription is activated by v2's own payment confirmation,
never by opening this page.
"""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from .legal import render

router = APIRouter(prefix="/pay", tags=["payment"])

_MESSAGES = {
    "success": ("تم استلام الدفع، ارجع للتطبيق", "تفعيل الاشتراك ممكن ياخد دقايق قليلة."),
    "fail": ("الدفع ما تمش", "ارجع للتطبيق وحاول تاني."),
    "pending": ("الدفع لسه قيد المراجعة", "أول ما يتأكد الاشتراك هيتفعل. ارجع للتطبيق وتابع حالته."),
}


@router.get("/done", response_class=HTMLResponse)
def done(status: str = ""):
    # The gateway may append its own "?..." to our URL; an unknown status is never shown as paid.
    title, text = _MESSAGES.get(status.split("?")[0], _MESSAGES["pending"])
    return render("pay_done", {"{{TITLE}}": title, "{{TEXT}}": text})
