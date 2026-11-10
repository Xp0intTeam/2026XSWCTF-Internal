from flask import Flask, send_file

app = Flask(__name__)


@app.route("/", methods=["GET"])
def index():
    return send_file("a_practical_tutorial_in_English.md.encrypted", as_attachment=True)


if __name__ == "__main__":
    app.run("0.0.0.0", 8000, debug=False)
