

function pollDeviceList() {
    const url = `/getDeviceList`;
    fetch(url)
        .then(response => {
            if (!response.ok) {
                throw new Error("Network response was not ok");
            }
            return response.text();    
        })
        .then(html => {
            //console.log(html);
            document.getElementById("device_table").innerHTML = html;
        })
        .catch(error => {
            console.error("Error during polling:", error);
            // TODO: handle error!
        });
}

//To start the first polling
document.addEventListener("DOMContentLoaded", function () {
    console.log("First device polling");
    pollDeviceList();
    });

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


