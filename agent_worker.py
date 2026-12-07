import json
import subprocess
import sys
import time
import requests

SERVER_URL = "https://qureo-solver-production-76919172.up.railway.app"
AGENT_SECRET = "1fba09c78bd0dc27b537b6d49bfc9459"  # نفس القيمة الموجودة في Variables على Railway

HEADERS = {
    "Authorization": f"Bearer {AGENT_SECRET}",
    "Content-Type": "application/json",
}


def run_agent_script(payload: dict) -> dict:
    proc = subprocess.run(
        [sys.executable, "agent.py"],
        input=json.dumps(payload, ensure_ascii=False),
        text=True,
        capture_output=True,
        timeout=240,
    )
    stdout = (proc.stdout or "").strip()
    if stdout:
        try:
            return json.loads(stdout.splitlines()[-1])
        except json.JSONDecodeError:
            return {"ok": False, "error": f"رد غير صالح من agent.py: {stdout}"}
    return {"ok": False, "error": proc.stderr.strip() or "لم يرجع agent.py أي نتيجة"}


def start_polling():
    print("[-] QUREO Agent Worker started...")
    while True:
        try:
            res = requests.get(f"{SERVER_URL}/agent/poll", headers=HEADERS, timeout=15)
            if res.status_code == 200:
                data = res.json()
                job = data.get("job")
                if job:
                    job_id = job.get("id")
                    job_type = job.get("type")
                    print(f"[!] تم استلام مهمة: {job_type} | id={job_id}")

                    payload = {
                        "action": "solve_chapter" if job_type == "solve" else "login",
                        "student_id": job.get("student_id"),
                        "password": job.get("password"),
                        "chapter_id": job.get("chapter_id"),
                        "db_answers_map": job.get("db_answers_map", {}),
                    }

                    result = run_agent_script(payload)
                    requests.post(
                        f"{SERVER_URL}/agent/result",
                        headers=HEADERS,
                        json={"id": job_id, "result": result},
                        timeout=30,
                    )
                    print("[+] تم إرسال النتيجة للسيرفر.")
            elif res.status_code == 401:
                print("[!] خطأ 401: تأكد من تطابق AGENT_SECRET مع Railway.")
            else:
                print(f"[!] استجابة غير متوقعة: {res.status_code}")

            time.sleep(3)
        except requests.exceptions.RequestException as e:
            print(f"[!] مشكلة اتصال بالسيرفر: {e}")
            time.sleep(5)
        except Exception as e:
            print(f"[!] خطأ أثناء التنفيذ: {e}")
            time.sleep(5)


if __name__ == "__main__":
    start_polling()
