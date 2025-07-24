from flask import Flask, render_template, request, redirect, make_response, jsonify
import configparser
from TestManager import TestManager
from LLMRegulationsManager import LLMRegulationsManager
from RequestHandler import RequestHandler
from threading import Thread
import psutil
from utils import get_mac_address,get_ip_address,get_wan_interface_iproute
import os
import json
from weasyprint import HTML
import io
import subprocess
import sys
from LLMAgent import LLMAgent

debug = True


config_file = "/opt/mulini/config.ini"
config = configparser.ConfigParser()
config.read(config_file)

try:
    basic_folder = config['GENERAL']['BasicFolder']
except:
    basic_folder = os.path.dirname(os.path.abspath(__file__))
    
log_file = basic_folder + "/logs/" + config['HTTP']['LogFile']
db_file = basic_folder + "/" + config['DB']['DBFile']
listen_port = int(config['HTTP']['Port'])
num_workers = int(config['TESTS']['DefaultNumWorkers'])


test_manager = TestManager(db_file = db_file,num_workers = num_workers)
llm_reg_manager = LLMRegulationsManager(db_file = db_file)
req_handler = RequestHandler(db_file = db_file,debug=debug)
llm_agent = LLMAgent()
llm_agent.init_agent()

app = Flask(__name__)

# context processor to pass os module to templates
@app.context_processor
def handle_context():
    return dict(os=os)

# index page
@app.route('/', methods=['GET'])
def index():
    _ , devices = req_handler.handle_get_device_list()
    
    return render_template('index.html',
                           devices=devices)

# function for periodical polling of the device list
@app.route('/getDeviceList', methods=['GET'])
def get_device_list():
    result , devices = req_handler.handle_get_device_list()   
    if not result:
        return {"error": "Error loading devices"}, 500
    return json.dumps(devices), 200

# about page
@app.route('/settings', methods=['GET'])
def settings():
    data = {}
    data["cpu"] = psutil.cpu_percent(interval=0.5)
    data["ram"] = psutil.virtual_memory().percent
    data["disk"] = psutil.disk_usage('/').percent
        
    data["num_workers"] = test_manager.get_num_workers()
    data["max_workers"] = 8
    data["wan_interface"] = get_wan_interface_iproute()
    data["lan_interface"] = config['DHCP']['Interfaces']
    data["wan_mac"] = get_mac_address(data["wan_interface"])
    data["lan_mac"] = get_mac_address(data["lan_interface"])
    data["ip_address"] = get_ip_address(data["wan_interface"])
    return render_template('settings.html', data=data)

# compliance page
@app.route('/compliance', methods=['GET', 'POST'])
def compliance():
    return render_template('compliance.html')

# regulations page
@app.route('/regulations_static', methods=['GET'])
def regulations_static():
    return render_template('regulations_static.html')

# cve page
@app.route('/cve', methods=['GET'])
def cve():
    return render_template('cve.html')

# ONLY FOR DEBUG
@app.route('/test_debug', methods=['GET'])
def test_debug():
    req_data = request.args
    try:
        step_number = int(req_data.get('step_number', 1))
    except:
        step_number = 1
    test_type = req_data.get('test_type', "local_connectivity")
    status = req_data.get('status', "waiting")
    device_id = 3
    
    active_test = {"instance_id":0,
                   "status":status,
                   "step_number":step_number,
                   "test_type":test_type,
                   "num_steps":3,
                   "device_id":1,
                   "debug":"true",
                   "test_type_id":test_type
                   }

    
    success, message = req_handler.handle_manage_test_request(device_id,test_type)    
    
    if not success:
        return {"error": message}, 400
    
    complete_tests = message["complete_tests"]
    
    return render_template('test_details.html',active_test = active_test, complete_tests=complete_tests,disable_polling=True)



#function to ask for instanced tests
@app.route('/get_device_info', methods=['POST'])
def get_device_info():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.form
        
    device_id = req_data.get('device_id',None)
    if not device_id:
        return {"error": "device_id is required"}, 400

    success, message = req_handler.handle_get_available_tests(device_id)
    if not success:
        return {"error": message}, 400
    
    return {"result": message}, 200


#function to ask for instanced tests
@app.route('/get_instanced_tests', methods=['POST'])
def get_instanced_tests():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.form
    
    device_id = req_data.get('device_id',None)
    if not device_id:
        return {"error": "device_id is required"}, 400
    
    success, message, return_code = req_handler.handle_get_instanced_tests(device_id)
    if not success:
        return {"error": message}, return_code
    
    return {"result": message}, return_code

#function to ask for instanced tests
@app.route('/get_available_tests', methods=['POST'])
def get_available_tests():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.form
        
    device_id = req_data.get('device_id',None)
    if not device_id:
        return {"error": "device_id is required"}, 400

    success, message, return_code = req_handler.handle_get_available_tests(device_id)
    if not success:
        return {"error": message}, return_code
    
    return {"result": message}, return_code


#function to start new test
@app.route('/start_new_test', methods=['POST'])
def start_new_test():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.form
        
    device_id = req_data.get('device_id',None)
    test_type = req_data.get('test_type',None)
    if not device_id or not test_type:
        return {"error": "device_id and test_type are required"}, 400

    # read user data if any
    user_data = {key: request.args.get(key) for key in request.args if key not in ["instance_id", "step_number"]}

    # handle the request
    success, message, return_code =  req_handler.handle_new_test_request(device_id,test_type,user_data=user_data)
    if not success:
        return {"error": message}, return_code
    return {"result":message}, return_code

#function to exec test stpes for a device.
# requires device_id and test_type OR test instance_id
@app.route('/exec_test', methods=['POST'])
def exec_test():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.form
        
    instance_id = req_data.get('instance_id', None)
    device_id = req_data.get('device_id', None)
    test_type = req_data.get('test_type', None)
    
    step_number = req_data.get('step_number', None)
    
    if instance_id is None and (device_id is None or test_type is None):
        return {"error":"you need to provide instance_id or (device_id,test_type)"}
    
    if step_number is None:
        return {"error": "step_number is required"}, 400
    
    try:
        step_number = int(step_number)
    except:
        return {"error": "step_number must be an integer"}, 400
    
    # read user data if any
    user_data = {key: req_data.get(key) for key in req_data if key not in ["instance_id", "step_number","device_id","test_type"]}
    
    # handle the request
    success, message, return_code =  req_handler.handle_exec_request(instance_id=instance_id,device_id=device_id,test_type=test_type, step_number=step_number,user_data=user_data)
    if not success:
        return {"error": message}, return_code
    return {"result":message}, return_code

# function to handle the device management (active, available and complete tests)
@app.route('/manage_device', methods=['GET'])
def manage_device():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args
    
    device_id = req_data.get('device_id', None)
    if device_id is None:
        return {"error":"You need to specify a device"}, 400
    
    success, message, return_code = req_handler.handle_manage_device_request(device_id)    
    
    if not success:
        return {"error": message}, return_code
    
    dev_info = message["dev_info"]
    active_tests = message["active_tests"]
    available_tests = message["available_tests"]
    complete_tests = message["complete_tests"]
    
    return render_template('device_details.html',
                        dev_info=dev_info,
                        active_tests = active_tests,
                        available_tests=available_tests,
                        complete_tests=complete_tests,
                        )


# function to handle the device management (active, available and complete tests)
@app.route('/llm_compliance', methods=['GET'])
def llm_compliance():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args
    
    device_id = req_data.get('device_id', None)
    if device_id is None:
        return {"error":"You need to specify a device"}, 400
    
    success, message, return_code = req_handler.handle_manage_device_request(device_id)    
    
    if not success:
        return {"error": message}, return_code
    
    dev_info = message["dev_info"]
    
    return render_template('llm_compliance_check.html',
                        dev_info=dev_info
                        )


@app.route('/send_text', methods=['POST'])
def send_text():
    data = request.get_json()
    provision = data.get('message', '')
    
    print(f"User sent message: {provision}")
    """
    # Comando per eseguire lo script in background (su Linux/macOS)
    cmd = [sys.executable, basic_folder+"/http_server/mulini_tests/reactive_compliance_agent.py", provision]

    # Avvia il processo in background senza bloccare Flask
    subprocess.Popen(cmd) #, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    """
    llm_agent.run(provision=provision, background=True)
    
    return jsonify({"message": "Message received!"}), 200


@app.route('/get_llm_response')
def get_llm_response():
    chunk_id = request.args.get('id', type=int)
    chunk_file = f"chunk_{chunk_id}.txt"
    if os.path.exists(chunk_file):
        with open(chunk_file, "r", encoding="utf-8") as f:
            content = f.read()
        try:
            os.remove(chunk_file)
        except Exception as e:
            print(f"Cannot remove {chunk_file}: {e}")
        return jsonify({"content": content})
    else:
        return jsonify({"content": ""})


# function to handle the info of the test of specific type for specific device
@app.route('/manage_test', methods=['GET'])
def manage_test():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args

    device_id = req_data.get('device_id', None)
    test_type = req_data.get('test_type', None)
    
    if device_id is None or test_type is None:
        return {"error":"You need to specify a device and the test type"}, 400
    
    success, message, return_code = req_handler.handle_manage_test_request(device_id,test_type)    
    
    if not success:
        return {"error": message}, return_code
    
    active_test = message["active_test"]
    complete_tests = message["complete_tests"]
    return render_template('test_details.html',
                        active_test = active_test,
                        complete_tests=complete_tests,
                        template_dir = basic_folder + "/http_server/templates"
                        )
    
# function to handle the info of the test of specific type for specific device
@app.route('/download_device_report', methods=['GET'])
def download_device_report():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args

    device_id = req_data.get('device_id', None)
    if device_id is None:
        return {"error":"You need to specify a device"}, 400
    
    
    success, message, return_code = req_handler.handle_download_device_report(device_id)
    
    if not success:
        return {"error": message}, return_code
    
    dev_info = message["dev_info"]
    complete_tests = message["complete_tests"]
    regulations_tested = message.get("regulations_tested", [])
    rendered_html = render_template('device_report.html',dev_info = dev_info,complete_tests=complete_tests,regulations_tested = regulations_tested, template_dir = basic_folder + "/http_server/templates")
    pdf_io = io.BytesIO()
    HTML(string=rendered_html).write_pdf(pdf_io)
    pdf_io.seek(0)
    # Send PDF as downloadable file
    response = make_response(pdf_io.read())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = 'attachment; filename="report.pdf"'
    return response


# function to handle periodical polling of the test status
@app.route('/polling_instanced_test', methods=['GET'])
def polling_instanced_test():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args

    instance_id = req_data.get('instance_id', None)
    
    if instance_id is None or instance_id is None:
        return {"error":"You need to specify the instanced test"}, 400
    
    success, message, return_code = req_handler.handle_polling_instanced_test(instance_id)    
    
    if not success:
        return {"error": message}, return_code
    
    active_test = message["active_test"]
    return render_template('instanced_test.html',
                        active_test = active_test,
                        template_dir = basic_folder + "/http_server/templates")
    
# function to handle the delete of the device
# TODO: remove all reference also in instanced tests and available tests
# TODO: if tests active, take countermeasures
@app.route('/delete_device', methods=['GET'])
def delete_device():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args
        
    device_id = req_data.get('device_id', None)
    if device_id is None:
        return {"error":"You need to specify a device"}, 400

    # handle delete of the device
    success, message, return_code = req_handler.handle_delete_device(device_id)
    if not success:
        return {"error": message}, return_code
    
    return {"result":"success"}, return_code



# function to handle the delete of an instanced_test
@app.route('/delete_instance', methods=['GET','POST'])
def delete_instance():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.form
        
    # get the instance_id from the request
    instance_id = req_data.get('instance_id', None)
    if instance_id is None:
        return {"error":"You need to specify an instanced test"}, 400

    # delete the test
    success, message, return_code = req_handler.handle_delete_instance(instance_id)
    if not success:
        return {"error": message}, return_code
    
    return {"result":"success"}, return_code




@app.route('/edit_settings', methods=['POST'])
def edit_settings():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.form
        
    num_workers = req_data.get('num_workers', None)
    if num_workers is None:
        return {"error":"You need to specify a device"}, 400
    
    try:
        num_workers = int(num_workers)
    except:
        return {"error": "num_workers must be an integer"}, 400

    test_manager.set_num_workers(num_workers)
    
    
    return {"result":"success"}, 200

# regulations page
@app.route('/regulations', methods=['GET'])
def regulations():
    custom_regulations, default_regulations = req_handler.handle_get_regulations()
    return render_template('regulations.html',custom_regulations=custom_regulations, default_regulations=default_regulations)

# regulations page
@app.route('/start_regulation', methods=['GET'])
def start_regulation():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args
    
    regulation_id = req_data.get('regulation_id', None)
    devices_list = req_data.get('devices', "[]")
    
    if regulation_id is None:
        return {"error":"You need to specify a regulation"}, 400
    
    try:
        devices_list = list(json.loads(devices_list))
    except Exception as e:
        print(e)
        return {"error": "devices must be a list"}, 400
    
    devices = []
    for dev in devices_list:
        # if it is a string or int, convert it to a list
        if isinstance(dev, str) or isinstance(dev, int):
            devices.append({"dev_id":dev})
        else:
            devices.append(dev)
    # handle enable regulation
    success, message, return_code = req_handler.handle_start_regulation(regulation_id,devices = devices)
    if not success:
        return {"error": message}, return_code
    
    return {"result":"success"}, return_code

# function to handle periodical polling of the regulation status
@app.route('/polling_regulation', methods=['GET'])
def polling_regulation():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args

    regulation_id = req_data.get('regulation_id', None)
    
    if regulation_id is None:
        return {"error":"You need to specify the regulation"}, 400
    
    success, message, return_code = req_handler.handle_polling_regulation(regulation_id)    
    
    if not success:
        return {"error": message}, return_code
    
    regulation = message["regulation"]
    return render_template('regulation_div.html',
                        r = regulation)

# handle uload of a custom regulation coming as PDF file
@app.route('/upload_regulation', methods=['POST'])
def upload_regulation():
    if 'file' not in request.files:
        return {"error": "No file part"}, 400
    
    pdf_file = request.files['file']
    regulations_folder = basic_folder + "/regulations"
    success, message, return_code = req_handler.handle_upload_regulation(pdf_file,regulations_folder)
    
    if not success:
        return {"error": message}, return_code
    
    return {"result":"success"}, return_code

# handle download of a custom regulation, thos without a link
@app.route('/download_regulation', methods=['GET'])
def download_regulation():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args

    regulation_id = req_data.get('regulation_id', None)
    
    if regulation_id is None:
        return {"error":"You need to specify the regulation"}, 400
    
    success, message, return_code = req_handler.handle_polling_regulation(regulation_id,extended_info=True)    
    
    if not success:
        return {"error": message}, return_code
    
    regulation = message["regulation"]
    regulation_file = regulation.get('file_path', None)
    print(regulation_file)
    # read the file and send it as a response
    try:
        with open(regulation_file, 'rb') as f:
            pdf_content = f.read()
    except Exception as e:
        print(e)
        return {"error": str(e)}, 500
    filename = regulation["name"] if regulation["name"] else regulation["full_name"] 
    response = make_response(pdf_content)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename="{filename}.pdf"'
    
    return response

@app.route('/delete_regulation', methods=['GET'])
def delete_regulation():
    if request.is_json:
        req_data = request.get_json()
    else:
        req_data = request.args

    regulation_id = req_data.get('regulation_id', None)
    
    if regulation_id is None:
        return {"error":"You need to specify the regulation"}, 400
    
    success, message, return_code = req_handler.handle_delete_regulation(regulation_id)    
    
    if not success:
        return {"error": message}, return_code
    
    return {"result":"success"}, return_code


def init_server():
    pass
    
if __name__ == "__main__":
    
    init_server()

    # print http running status in log
    with open(log_file, 'a') as log:
        log.write(f"HTTP server running on port {listen_port}\n")
        
    #start the test manager on a seprate thread
    tm_thread = Thread(target=test_manager.run)
    tm_thread.daemon = True
    tm_thread.start()
    
    #start the LLM Regulation Parser
    llm_reg_thread = Thread(target=llm_reg_manager.run)
    llm_reg_thread.daemon = True
    llm_reg_thread.start()
    
    # start the flask app
    app.run(debug=True, host='0.0.0.0', port=listen_port)