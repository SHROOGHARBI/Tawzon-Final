from fastapi import FastAPI, Form, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import json
import re
from datetime import datetime
from openai import OpenAI
from weasyprint import HTML

app = FastAPI()

# ربط ملفات static
app.mount("/static", StaticFiles(directory="static"), name="static")

# إعداد templates
templates = Jinja2Templates(directory="templates")

# تهيئة عميل OpenAI مع مفتاح API (غيّر المفتاح هنا)
client = OpenAI(api_key=".................")

class QuestionRequest(BaseModel):
    question: str

def generate_shariah_answer(question: str) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You are a professional assistant specialized in Islamic finance, particularly in AAOIFI Shariah standards. "
                "You help users understand and apply these standards clearly and accurately. "
                "Introduce yourself only once, use a helpful and respectful tone, and politely inform users if the topic is unrelated."
            )
        },
        {"role": "user", "content": f"Question: {question}"}
    ]

    response = client.chat.completions.create(
        model="gpt-4",
        messages=messages,
        timeout=60
    )

    return response.choices[0].message.content

def generate_saving_plan_pdf(data: dict) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "أنت مستشار مالي محترف.\n"
                "مهمتك إعداد خطة ادخار شهرية تناسب المستخدم.\n"
                "❗️اخاطبه بشكل مباشر باستخدام 'أنت' فقط.\n"
                "❗️اشرح له لماذا هذه الخطة مناسبة له، بدون تبرير حسابي مفصل.\n"
                "✅ أضف نصائح وتوجيهات عملية لتحسين قدرته على الادخار:\n"
                "- ابحث عن دخل إضافي.\n"
                "- قلل من النفقات غير الضرورية.\n"
                "- فكر بخيارات مرنة مثل تقليل الهدف أو تمديد المدة.\n"
                "\n"
                "📌 القيود:\n"
                "- لا يجب أن يزيد مبلغ الادخار عن 40٪ من دخله الشهري.\n"
                "- اترك على الأقل 60٪ من الدخل للنفقات المعيشية.\n"
                "\n"
                "📤 الإخراج يكون بصيغة JSON فقط، ويحتوي على:\n"
                "- 'reason': فقرة بأسلوب مباشر تشرح لماذا الخطة مناسبة لك، مع نصائح عملية.\n"
                "- 'plan': قائمة من الشهور والمبالغ بصيغة:\n"
                "    - 'الشهر'\n"
                "    - 'المبلغ'\n"
                "\n"
                "📛 لا تكتب أي شيء خارج JSON إطلاقاً."
            )
        },
        {
            "role": "user",
            "content": (
                f"العمر: {data['age']}\n"
                f"مصدر الدخل: {data['income_source']}\n"
                f"الدخل الشهري: {data['monthly_income']} ريال\n"
                f"المبلغ المطلوب ادخاره شهرياً: {data['savings_goal']} ريال\n"
                f"الهدف من الادخار: {data['goal_description']}\n"
                f"بداية الادخار: {data['start_month']}\n"
                "أنشئ الخطة بأسلوب مخاطبة مباشر وواقعي. قم بإرجاع JSON فقط."
            )
        }
    ]

    response = client.chat.completions.create(
        model="gpt-4",
        messages=messages,
        temperature=0.3,
        timeout=60
    )

    raw_output = response.choices[0].message.content.strip()

    try:
        json_match = re.search(r'\{.*\}', raw_output, re.DOTALL)
        if json_match:
            raw_output = json_match.group(0)

        parsed = json.loads(raw_output)

        if "reason" not in parsed or "plan" not in parsed:
            raise ValueError("Missing required fields in response")

        reason = parsed["reason"]
        plan = parsed["plan"]
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON response: {e}")
    except Exception as e:
        raise ValueError(f"Error processing the response: {e}") from e

    html_content = f"""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><style>
    body {{ font-family: Arial; direction: rtl; padding: 50px; line-height: 1.8; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 30px; }}
    th, td {{ border: 1px solid #555; padding: 12px; }}
    th {{ background-color: #f2f2f2; font-weight: bold; }}
    </style></head><body>
    <h1 style="text-align:center;">خطة الادخار الشهرية</h1>
    <p><strong>العمر:</strong> {data['age']}</p>
    <p><strong>مصدر الدخل:</strong> {data['income_source']}</p>
    <p><strong>الدخل الشهري:</strong> {data['monthly_income']} ريال</p>
    <p><strong>المبلغ المستهدف للادخار:</strong> {data['savings_goal']} ريال</p>
    <p><strong>الهدف من الادخار:</strong> {data['goal_description']}</p>
    <p><strong>بداية الادخار:</strong> {data['start_month']}</p>
    <p><strong>سبب الخطة:</strong> {reason}</p>
    <table><thead><tr><th>الشهر</th><th>مبلغ الادخار (ريال)</th></tr></thead><tbody>
    """

    for item in plan:
        html_content += f"<tr><td>{item['الشهر']}</td><td>{item['المبلغ']}</td></tr>"

    html_content += "</tbody></table></body></html>"

    filename = f"saving_plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    HTML(string=html_content).write_pdf(filename)
    return filename

@app.get("/", response_class=HTMLResponse)
async def form_page(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/ask")
async def ask_question(request: QuestionRequest):
    answer = generate_shariah_answer(request.question)
    return {"answer": answer}

@app.post("/generate")
async def generate_plan(
    age: int = Form(...),
    income_source: str = Form(...),
    monthly_income: float = Form(...),
    savings_goal: float = Form(...),
    goal_description: str = Form(...),
    start_month: str = Form(...)
):
    input_data = {
        "age": age,
        "income_source": income_source,
        "monthly_income": monthly_income,
        "savings_goal": savings_goal,
        "goal_description": goal_description,
        "start_month": start_month
    }
    pdf_path = generate_saving_plan_pdf(input_data)
    return FileResponse(path=pdf_path, filename="saving_plan.pdf", media_type="application/pdf")

