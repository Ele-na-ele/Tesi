

function pollDeviceList() {
    const url = `/getDeviceList`;
    fetch(url)
        .then(response => {
            if (!response.ok) {
                throw new Error("Network response was not ok");
            }
            return response.text();    
        })
        .then(device_list => {
            // read device table and build list of ids and connected status to check if something changed
            const deviceTable = document.querySelectorAll("#device_table tr");
            const deviceStatus = {};
            deviceTable.forEach(row => {
                const rowId = row.id;
                let id = null;
                if (rowId && rowId.startsWith("row-")) {
                    id = rowId.substring(4);
                }  
                if (id) {
                    const connected = row.getAttribute("connected");  
                    deviceStatus[id] = connected;
                }
            }
            );
            // parse device_list as json, then build ids and connected status from this list
            const deviceList = JSON.parse(device_list);
            
            const newDeviceStatus = {};
            deviceList.forEach(device => {
                newDeviceStatus[device.dev_id] = device.connected ? "True": "False";
            });

            // compare the two objects and check if something changed
            let changed = false;
            if (Object.keys(deviceStatus).length !== Object.keys(newDeviceStatus).length) {
                changed = true;
            }
            // compare the list of ids
            else{
                // if the length is the same, compare each id and connected status
                const deviceStatusKeys = Object.keys(deviceStatus);
                const newDeviceStatusKeys = Object.keys(newDeviceStatus);

                // Compare keys (ids)
                for (const id of deviceStatusKeys) {
                    if (!newDeviceStatusKeys.includes(id)) {
                        changed = true;
                        break;
                    }
                }
                // Compare connected status if keys are the same
                if (!changed) {
                    for (const id of deviceStatusKeys) {
                        if (deviceStatus[id] !== newDeviceStatus[id]) {
                            changed = true;
                            
                            break;
                        }
                    }
                }
            }
            console.log("Polling changed:", changed);
            if(changed){
                
                //update table
                updateDeviceTable(deviceList);
            }

            //console.log(html);
            //document.getElementById("device_table").innerHTML = html;
            
        })
        .catch(error => {
            console.error("Error during polling:", error);
            // TODO: handle error!
        });
}
function updateDeviceTable(deviceList) {
    const tableBody = document.getElementById("device-table-body");
    tableBody.innerHTML = ""; // Clear existing rows

    deviceList.forEach(device => {
        const row = document.createElement("tr");
        row.id = `row-${device.id}`;

        // Connection status icon
        const statusTd = document.createElement("td");
        const statusDiv = document.createElement("div");
        statusDiv.style.display = "flex";
        statusDiv.style.justifyContent = "center";
        const statusImg = document.createElement("img");
        statusImg.className = "config";
        statusImg.src = device.connected ? "static/svg/connected.svg" : "static/svg/disconnected.svg";
        statusDiv.appendChild(statusImg);
        statusTd.appendChild(statusDiv);
        row.appendChild(statusTd);

        // Device icon
        const iconTd = document.createElement("td");
        iconTd.className = "table-image";
        const iconImg = document.createElement("img");
        iconImg.className = "icon";
        iconImg.src = device.icon;
        iconTd.appendChild(iconImg);
        row.appendChild(iconTd);

        // Device name
        const nameTd = document.createElement("td");
        nameTd.textContent = device.name;
        row.appendChild(nameTd);

        // Device type
        const typeTd = document.createElement("td");
        typeTd.className = "device-type";
        typeTd.textContent = device.type_name;
        row.appendChild(typeTd);

        
        // Device vendor
        //const vendorTd = document.createElement("td");
        //vendorTd.className = "device-vendor";
        //vendorTd.textContent = device.vendor;
        //row.appendChild(vendorTd);
        
        // AI Agent Link
        const aiAgentTd = document.createElement("td");
        aiAgentTd.className = "table-image";
        const aiAgentLink = document.createElement("a");
        aiAgentLink.href = `/llm_compliance?device_id=${device.dev_id}`;
        const aiAgentImg = document.createElement("img");
        aiAgentImg.src = "static/svg/robot.svg";
        aiAgentImg.className = "config";
        aiAgentImg.alt = "AI Agent";
        aiAgentLink.appendChild(aiAgentImg);
        aiAgentTd.appendChild(aiAgentLink);
        row.appendChild(aiAgentTd);

        // Manage link
        const manageTd = document.createElement("td");
        manageTd.className = "table-image";
        const manageLink = document.createElement("a");
        manageLink.href = `/manage_device?device_id=${device.dev_id}`;
        const manageImg = document.createElement("img");
        manageImg.src = "static/config.png";
        manageImg.className = "config";
        manageImg.alt = "Details";
        manageLink.appendChild(manageImg);
        manageTd.appendChild(manageLink);
        row.appendChild(manageTd);

        // Delete link
        const deleteTd = document.createElement("td");
        deleteTd.className = "table-image";
        const deleteLink = document.createElement("a");
        deleteLink.href = "javascript:void(0);";
        deleteLink.setAttribute("onclick", `confirmDelete('${device.dev_id}')`);
        const binDiv = document.createElement("div");
        binDiv.className = "bin-icon";
        const binDefault = document.createElement("img");
        binDefault.src = "static/svg/bin.svg";
        binDefault.className = "bin-default";
        binDefault.alt = "Delete";
        const binHover = document.createElement("img");
        binHover.src = "static/svg/bin-hover.svg";
        binHover.className = "bin-hover";
        binHover.alt = "Delete";
        binDiv.appendChild(binDefault);
        binDiv.appendChild(binHover);
        deleteLink.appendChild(binDiv);
        deleteTd.appendChild(deleteLink);
        row.appendChild(deleteTd);

        tableBody.appendChild(row);





    });
}

//To start the first polling
document.addEventListener("DOMContentLoaded", function () {
    //pollDeviceList();
    setInterval(() => {
        pollDeviceList(); 
    }, 5000); // 5000ms = 5 second
    });

/*
document.addEventListener("DOMContentLoaded", function () {
    const targetNode = document.getElementById('device_table');
    
    const observer = new MutationObserver(function (mutationsList, observer) {
    setTimeout(() => {
        pollDeviceList(); 
    }, 5000); // 5000ms = 5 second
    });
    
    const config = { childList: true, subtree: true };
    
    if (targetNode) {
    observer.observe(targetNode, config);
    }
    });
*/

