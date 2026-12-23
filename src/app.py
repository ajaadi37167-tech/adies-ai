import os
import uuid
import json
import urllib.request
import urllib.error

from flask import Flask, render_template, request, jsonify, session

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "adies-secret-local-2026")

MODEL = "gemini-3.5-flash-lite"
API_KEY = None

percakapan = {}

@app.route("/")
def beranda():
    return render_template("index.html")

@app.route("/api/chat", methods=["POST"])
def chat():
    global API_KEY

    cloudflare_env = request.environ.get("workers.env")
API_KEY = getattr(cloudflare_env, "GEMINI_API_KEY", None)

    if not API_KEY:
        return jsonify({"error": "API KEY belum tersedia di server."}), 500

    data = request.get_json(silent=True) or {}
    pesan = data.get("message", "").strip()

    if not pesan:
        return jsonify({"error": "Pesan tidak boleh kosong."}), 400

    sid = session.get("sid")
    if not sid:
        sid = str(uuid.uuid4())
        session["sid"] = sid

    if sid not in percakapan:
        percakapan[sid] = []

    riwayat = percakapan[sid]
    riwayat.append({"role": "user", "parts": [{"text": pesan}]})

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        f"models/{MODEL}:generateContent"
    )

    isi = {
        "systemInstruction": {
            "parts": [{
                "text": (
                    "Nama kamu ADIES. Kamu adalah asisten AI pribadi "
                    "yang ramah, cerdas, dan membantu. Jawab dalam "
                    "Bahasa Indonesia dengan jelas."
                )
            }]
        },
        "contents": riwayat[-12:]
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(isi).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": API_KEY
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            hasil = json.loads(response.read().decode("utf-8"))

        jawaban = hasil["candidates"][0]["content"]["parts"][0]["text"]

        riwayat.append({
            "role": "model",
            "parts": [{"text": jawaban}]
        })

        percakapan[sid] = riwayat[-12:]

        return jsonify({"reply": jawaban})

    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        riwayat.pop()
        return jsonify({
            "error": "Gemini API error: " + detail[:500]
        }), 502

    except Exception as e:
        riwayat.pop()
        return jsonify({"error": str(e)}), 500


@app.route("/api/clear", methods=["POST"])
def hapus_chat():
    sid = session.get("sid")
    if sid:
        percakapan.pop(sid, None)
    return jsonify({"message": "Percakapan berhasil dihapus."})


@app.route("/health")
def health():
    return jsonify({"status": "ADIES ONLINE"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
