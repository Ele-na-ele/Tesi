function pollTestStatus(forward = false) {
    const statusText = document.getElementById("statusText");
    if (statusText.textContent.trim() === "complete" || statusText.textContent.trim() === "failed") {
        const deviceId = "{{ active_test.device_id }}"
        const testType = "{{ active_test.test_type }}";
        if (deviceId && testType) {
            window.location.href = `/manage_test?device_id=${deviceId}&test_type=${testType}`;
        }
        else {
            console.log("ISSUE WITH PARAMS");
        }
    }
    if (statusText && !forward && statusText.textContent.trim() === "waiting") return;
    const instanceID = { active_test.instance_id }
};
const url = `/check_instance?instance_id=${instanceID}`;
fetch(url)
    .then(response => {
        if (!response.ok) {
            throw new Error("Network response was not ok");
        }
        return response.text();
    })
    .then(html => {
        console.log(html);
        document.getElementById("instanced_test").innerHTML = html;
    })
    .catch(error => {
        console.error("Error during polling:", error);
        // TODO: handle error!
    });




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
    const is_debug = "{{ active_test.debug if active_test.debug is not none else 'false' }}";
    console.log("Static: ", is_debug);
    if (!is_debug)
        pollTestStatus();
});

document.addEventListener("DOMContentLoaded", function () {
    const targetNode = document.getElementById('instanced_test');

    const observer = new MutationObserver(function (mutationsList, observer) {
        setTimeout(() => {
            pollTestStatus();
        }, 1000); // 1000ms = 1 second
    });

    const config = { childList: true, subtree: true };

    if (targetNode) {
        observer.observe(targetNode, config);
    }
});

function deleteTest(instanceId) {
    if (confirm("Are you sure you want to delete this test result?")) {
        fetch(`/delete_test?instance_id=${instanceId}`, {
            method: 'GET',
        })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    // Remove the row from the table
                    document.getElementById(`test-${instanceId}`).remove();
                    document.getElementById(`details-${instanceId}`).remove();
                    alert("Test deleted successfully.");
                } else {
                    alert("Failed to delete the test. Try again.");
                }
            })
            .catch(error => {
                console.error("Error deleting the test:", error);
                alert("An error occurred. Please try again.");
            });
    }
}

function toggleDetails(instanceId) {
    const detailsRow = document.getElementById(`details-${instanceId}`);
    if (detailsRow.style.display === "none") {
        detailsRow.style.display = "table-row";
    } else {
        detailsRow.style.display = "none";
    }
}