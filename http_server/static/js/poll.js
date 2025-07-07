function checkCompleted(){
    const statusText = document.getElementById("statusText");
    if (statusText.textContent.trim() === "complete" || statusText.textContent.trim() === "failed") {
        const deviceId = document.getElementById("device_id").value;
        const testType = document.getElementById("test_type").value;
        if (deviceId && testType) {
            window.location.href = `/manage_test?device_id=${deviceId}&test_type=${testType}`;
        }
        else{
            console.log("There are some issues with the params"); 
        }
    }
}


function pollTestStatus(forward = false) {
    const statusText = document.getElementById("statusText");
    if(statusText && !forward && statusText.textContent.trim() === "waiting") return;
    const instanceID = document.getElementById("instance_id").value;
    const url = `/polling_instanced_test?instance_id=${instanceID}`;
    fetch(url)
        .then(response => {
            if (!response.ok) {
                throw new Error("Network response was not ok");
            }
            return response.text();    
        })
        .then(html => {
            //console.log(html);
            document.getElementById("instanced_test").innerHTML = html;
        })
        .catch(error => {
            console.error("Error during polling:", error);
            // TODO: handle error!
        });
}



function submitInteractiveStep() {
const instance_Id = document.getElementById("formInstanceId").value;
const step_Number = document.getElementById("formStepNumber").value;

const payload = {
instance_id: instance_Id,
step_number: step_Number
};

fetch("/exec_test", {
method: "POST",
headers: {
"Content-Type": "application/json"
},
body: JSON.stringify(payload)
})
.then(async (response) => {
if (response.ok) {
const data = await response.json();
pollTestStatus(true); // TO TEST
} else {
const err = await response.json();
console.error("Server error:", err.message || "Unknown error");
// TODO: Show error message to user
}
})
.catch(error => {
console.error("Fetch error:", error);
// TODO: Show network error to user
});
}

//To start the first polling
document.addEventListener("DOMContentLoaded", function () {
console.log("FIrst polling");
checkCompleted();
pollTestStatus();
});

document.addEventListener("DOMContentLoaded", function () {
const targetNode = document.getElementById('instanced_test');

const observer = new MutationObserver(function (mutationsList, observer) {
checkCompleted();
setTimeout(() => {
    pollTestStatus(); 
}, 1000); // 1000ms = 1 second
});

const config = { childList: true, subtree: true };

if (targetNode) {
observer.observe(targetNode, config);
}
});

