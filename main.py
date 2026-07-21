import os
import json
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pypdf import PdfReader

# โหลดค่าจากไฟล์ .env
load_dotenv()

# ดึงค่า API Key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# กำหนดค่าเริ่มต้นสำหรับ Client ของ SDK ตัวใหม่ (google-genai)
client = genai.Client(api_key=GEMINI_API_KEY)

# ปรับโมเดลมาใช้รุ่นที่ให้บริการเต็มรูปแบบและเสถียร เช่น gemini-2.5-flash หรือ gemini-1.5-flash
MODEL_NAME = 'gemini-3.1-flash-lite'

app = Flask(__name__, template_folder='.', static_folder='.')

def extract_text_from_pdf(file_stream):
    """ฟังก์ชันดึงข้อความจากไฟล์ PDF"""
    try:
        reader = PdfReader(file_stream)
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        return text
    except Exception as e:
        raise Exception(f"ไม่สามารถอ่านไฟล์ PDF ได้: {str(e)}")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/generate-materials', methods=['POST'])
def generate_materials():
    try:
        text_content = ""

        # 1. ตรวจสอบไฟล์อัปโหลด
        if 'file' in request.files:
            file = request.files['file']
            if file and file.filename != '':
                filename = file.filename.lower()
                
                if filename.endswith('.txt'):
                    text_content = file.read().decode('utf-8', errors='ignore')
                elif filename.endswith('.pdf'):
                    text_content = extract_text_from_pdf(file)
                else:
                    return jsonify({"status": "error", "message": "รูปแบบไฟล์ไม่รองรับ (ระบบรองรับ .txt และ .pdf)"}), 400

        # 2. กรณีใช้ข้อความดิบ
        if not text_content.strip() and 'text' in request.form:
            text_content = request.form['text'].strip()

        # 3. หากไม่มีข้อมูล
        if not text_content.strip():
            return jsonify({"status": "error", "message": "กรุณาใส่เนื้อหาบทเรียนหรืออัปโหลดไฟล์ประมวลผล"}), 400

        # ตั้งค่า Prompt คำสั่งสำหรับส่งให้ AI
        prompt = f"""
        คุณคือผู้ช่วยการเรียนรู้อัจฉริยะ (KKU Smart Study Buddy) จงวิเคราะห์ข้อความหรือเอกสารบทเรียนที่กำหนดให้ต่อไปนี้ และสร้างผลลัพธ์การเรียนรู้ 3 ส่วนในรูปแบบ JSON เท่านั้น โดยห้ามมีข้อความอื่นนอกเหนือจาก JSON นี้

        โครงสร้าง JSON ที่ต้องการ:
        {{
          "summary": "เขียนสรุปย่อใจความสำคัญของเนื้อหาเป็นหัวข้อที่อ่านง่ายในรูปแบบ Markdown ห้ามสั้นจนเกินไป ครอบคลุมประเด็นสำคัญทั้งหมด",
          "flashcards": [
            {{
              "term": "คำศัพท์สำคัญ หรือ หัวข้อย่อยหลัก (ภาษาไทยหรืออังกฤษตามเนื้อหา)",
              "definition": "คำอธิบายสั้นๆ ของคำศัพท์หรือหัวข้อนั้น"
            }}
          ],
          "quiz": [
            {{
              "question": "คำถามปรนัย (4 ตัวเลือก) เพื่อทดสอบความรู้ความเข้าใจจากเนื้อหา",
              "options": ["ตัวเลือกที่ 1", "ตัวเลือกที่ 2", "ตัวเลือกที่ 3", "ตัวเลือกที่ 4"],
              "answer": 0,  // ดัชนีตัวเลือกที่ถูกต้อง (0, 1, 2, หรือ 3)
              "explanation": "คำอธิบายเฉลยอย่างละเอียดว่าทำไมตัวเลือกนี้ถึงถูก"
            }}
          ]
        }}

        สร้างข้อสอบอย่างน้อย 3 ข้อ และบัตรคำอย่างน้อย 4 ชุด ตามความเหมาะสมของเนื้อหา

        เนื้อหาบทเรียน:
        \"\"\"
        {text_content}
        \"\"\"
        """

        # การเรียกใช้แบบจำกัดรูปแบบผลลัพธ์ (Structured Outputs) บน SDK ใหม่
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"  # บังคับการส่งข้อมูลกลับเป็น JSON
            )
        )
        
        # แปลงข้อมูล String JSON เป็น Python Object
        result_json = json.loads(response.text)

        return jsonify({
            "status": "success",
            "data": result_json
        })

    except Exception as e:
        print(f"Error occurring: {str(e)}")
        return jsonify({
            "status": "error",
            "message": f"เกิดข้อผิดพลาดในการประมวลผลของ AI: {str(e)}"
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)