from flask import Flask, render_template, request, redirect
import configparser
from Devices import Devices

config_file = "/home/fabio/Desktop/mulini/mulini-app/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
listen_port = config['HTTP']['Port']
log_file = config['HTTP']['LogFile']

app = Flask(__name__)

@app.route('/', methods=['GET'])
def index():
    devices = []
    return render_template('index.html',devices=devices)



if __name__ == "__main__":

    # print http running status in log
    with open(log_file, 'a') as log:
        log.write(f"HTTP server running on port {listen_port}\n")
        
    app.run(debug=True, host='0.0.0.0', port=listen_port)