from flask import Flask, render_template, request, redirect
import configparser
from DBDevices import Devices
from DatabaseConnection import DatabaseConnection
from TestManager import TestHandler

config_file = "/home/fabio/Desktop/mulini/mulini-app/config.ini"
config = configparser.ConfigParser()
config.read(config_file)
listen_port = config['HTTP']['Port']
log_file = config['HTTP']['LogFile']
db_file = config['DB']['DBFile']


devices = Devices()

test_manager = TestManager
test_handler = TestHandler(num_workers=10)

app = Flask(__name__)
"""
@app.route('/', methods=['GET'])
def index():
    #devs = devices.get()
    return render_template('index.html',devices=devices)

"""
# index page
@app.route('/', methods=['GET'])
def index():
    devices.connectDB(db_file)
    devices.loadDevices()
    devices.disconnectDB()
    return render_template('index.html',
                           devices=devices)

# device page
@app.route('/settings', methods=['GET', 'POST'])
def settings():
    return render_template('settings.html')

# about page
@app.route('/about', methods=['GET'])
def about():
    return render_template('about.html')

# advanced page
@app.route('/advanced', methods=['GET'])
def advanced():
    return render_template('advanced.html')

#function to ask for instanced tests
@app.route('/get_instanced_tests', methods=['POST'])
def get_instanced_tests():
    device_id = request.args.get('device_id')
    if not device_id:
        return {"error": "device_id is required"}, 400

    devices.connectDB(db_file)
    instanced_tests = devices.getInstancedTests(device_id)
    devices.disconnectDB()

    return {"instanced_tests": instanced_tests}, 200




if __name__ == "__main__":

    # print http running status in log
    with open(log_file, 'a') as log:
        log.write(f"HTTP server running on port {listen_port}\n")
        
    app.run(debug=True, host='0.0.0.0', port=listen_port)