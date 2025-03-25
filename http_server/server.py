from flask import Flask, render_template, request, redirect
from itertools import count

devices = []


app = Flask(__name__)

@app.route('/', methods=['GET'])
def index():
    return render_template('index.html',devices=devices)

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0')