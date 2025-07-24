document.addEventListener("DOMContentLoaded", function () {
    // Initialize the upload section and loading screen and listeners
    const uploadForm = document.querySelector('#upload-form');
    const uploadSection = document.getElementById('uploadSection');
    const loadingScreen = document.getElementById('loadingScreenUpload');
    const pollingIntervals = {};
    const pollingTime = 3000 ; // in ms
    document.querySelector('#btn-open-upload').addEventListener('click', openUploadSection);
    document.querySelector('#btn-upload-form').addEventListener('click', submitUploadForm);

    //add listener for each regulation div
    document.querySelectorAll('.regulation-div').forEach(div => {
        addListenersRegulation(div);
    });

    // Function to create a regulation div element.
    //IN PROGRESS
    function createRegulationDiv(regulation) {
        // Create a new regulation div element
        const regulationDiv = document.createElement('div');
        regulationDiv.classList.add('regulation-div');
        regulationDiv.setAttribute('regulation_id', regulation.id);
        
    }

    function submitUploadForm(event) {
        if (event)
            event.preventDefault();
        // check if a file is selected
        const fileInput = uploadForm.querySelector('#input-select-file');
        if (!fileInput.files.length) {
            alert('Please select a file to upload.');
            return;
        }

        const formData = new FormData(uploadForm);
        uploadSection.style.display = 'none';
        loadingScreen.style.display = 'flex';
        fetch('/upload_regulation', {
            method: 'POST',
            body: formData
        })
            .then(response => response.json())
            .then(data => {
                loadingScreen.style.display = 'none';
                if (data.result == "success") {
                    alert('Upload successful!');
                    location.reload();
                } else {
                    alert(data.error || 'Upload failed.');
                    uploadSection.style.display = 'block';
                }
            })
            .catch(error => {
                loadingScreen.style.display = 'none';
                alert('Error uploading file: ' + error);
                uploadSection.style.display = 'block';
            });
    }

    // Function to open or close the upload section
    function openUploadSection() {
        var uploadSection = document.getElementById("uploadSection");
        if (uploadSection.style.display === "none") {
            uploadSection.style.display = "block";
        } else {
            uploadSection.style.display = "none";
        }
    }

    // Function to check if the arrow toggle is active for a given regulation ID
    function isArrowToggleActive(reg_id) {
        const arrowToggle = document.querySelector(`.arrow-toggle[regulation_id="${reg_id}"]`);
        if (!arrowToggle) {
            return false;
        }
        return arrowToggle.classList.contains('active');
    }

    // Function to add all event listeners to a regulation div
    function addListenersRegulation(regulation_div) {
        // add event listener to the arrow toggle (for devices)
        const arrowToggle = regulation_div.querySelector('.regulation-content .arrow-toggle');
        if (arrowToggle) {
            arrowToggle.addEventListener('click', toggleDevices);
        }

        // add event listener to the regulation slider
        const regulationSlider = regulation_div.querySelector('.regulation-slider');
        if (regulationSlider) {
            regulationSlider.addEventListener('change', handleRegulationToggle);
        }

        // add event listener for toggle-container
        const container = regulation_div.querySelector('.toggle-container');
        if (container) {
            const arrow = container.querySelector('.arrow');
            const hiddenContent = container.querySelector('.hidden-content');

            container.addEventListener('click', () => {
                isHidden = hiddenContent.classList.toggle('hide');
                hiddenContent.style.display = isHidden ? 'none' : 'block';
                if (isHidden) {
                    arrow.classList.remove('up');
                    arrow.classList.add('down');
                } else {
                    arrow.classList.remove('down');
                    arrow.classList.add('up');
                }
            });

        }

        //add event listener for start buttons
        regulation_div.querySelectorAll('.btn.start').forEach(button => {
            button.addEventListener('click', startRegulation);
        });

        //add listener for delete buttons
        regulation_div.querySelectorAll('.btn.delete-regulation').forEach(button => {
            button.addEventListener('click', deleteRegulation)
        });

    }

    // Function to fetch regulation content via polling
    function fetchRegulationContent(regId) {

        const wasDeviceListExpanded = isArrowToggleActive(regId);
        fetch(`/polling_regulation?regulation_id=${regId}`)
            .then(response => {
                if (response.status === 200) return response.text();
                else throw new Error(`Errore ${response.status} dal server`);
            })
            .then(html => {
                //const wrapper = document.getElementById(`regulation_div_${regId}`);
                const reg_div = document.querySelector(`.regulation-div[regulation_id="${regId}"]`);
                const reg_content = reg_div.querySelector(".regulation-content");
                const reg_header = reg_div.querySelector(".riga-superiore");
                const reg_more_details = reg_div.querySelector(".hidden-content");
                const tempDiv = document.createElement('div');
                tempDiv.innerHTML = html;

                if (reg_content) {
                    //vecchio ul
                    const oldUl = reg_content.querySelector('.device-requirements ul');

                    if (wasDeviceListExpanded) {
                        // nuovo ul
                        const deviceRequirements = tempDiv.querySelector(".regulation-content .device-requirements");
                        if (deviceRequirements) {
                            const arrowToggle = deviceRequirements.querySelector(".arrow-toggle");
                            const additionalDevices = deviceRequirements.querySelectorAll(".additional-device");
                            const toggleLabel = deviceRequirements.querySelector(".toggle-label");

                            if (arrowToggle)
                                arrowToggle.classList.add("active");
                            additionalDevices.forEach(el => el.style.display = "flex");
                            if (toggleLabel) toggleLabel.textContent = "Show less";
                        }
                    }
                    // replace the old ul with the new one
                    //wrapper.querySelector('.device-requirements ul').innerHTML = tempDiv.querySelector('.device-requirements ul').innerHTML;
                    reg_content.innerHTML = tempDiv.querySelector(".regulation-content").innerHTML;
                }
                if (reg_header) {
                    reg_header.innerHTML = tempDiv.querySelector('.riga-superiore').innerHTML;
                }
                if (reg_more_details) {
                    reg_more_details.innerHTML = tempDiv.querySelector('.hidden-content').innerHTML;
                }
                addListenersRegulation(reg_div);
                checkPollingRegulation(reg_div);
            })
            .catch(err => {
                console.error("Polling error:", err);
            });
    }

    // Function to check if polling should be enabled for a regulation div
    function checkPollingRegulation(regulationDiv) {
        const regId = regulationDiv.getAttribute("regulation_id");
        if (!regId) {
            console.log(`No regulation_id found for div:`, regulationDiv);
            return;
        }
        var enablePolling = regulationDiv.querySelector(".regulation-content .regulation-summary").getAttribute("enable_polling") == "True";
        // get the toggle: the closest input checkbox with class regulation-slider, not inside the div
        const enableSlider = regulationDiv.querySelector(".regulation-slider");
        var enableStatus = true;

        if (enableSlider) {
            enableStatus = enableSlider.checked;
        }

        enableStatus = enableStatus && enablePolling;
        console.log(enableStatus)

        // poll only if the regulation toggle is checked
        if (enableStatus) {
            if (!pollingIntervals[regId]) {
                console.log(`Inizio polling per regulation ${regId}`);
                pollingIntervals[regId] = setInterval(() => {
                    fetchRegulationContent(regId);
                }, pollingTime);
            }
            //div.classList.remove("hidden-content");
        } else {
            if (pollingIntervals[regId]) {
                console.log(`Stop polling per regulation ${regId}`);
                clearInterval(pollingIntervals[regId]);
                delete pollingIntervals[regId];
            }
        }
    }

    //define and execute only once
    (function checkPolling() {
        //document.querySelectorAll("[id^='regulation_div_']").forEach(div => {
        document.querySelectorAll(".regulation-div").forEach(div => checkPollingRegulation(div));
    })();

    // Function to start a regulation test
    function startRegulation(reg_id) {
        reg_id = this.value || reg_id;
        devices = [];
        // implement here for devices
        console.log("Starting test for regulation with ID: " + reg_id, "devices: " + devices);
        //
        fetch("/start_regulation?regulation_id=" + reg_id, {
            method: 'GET',
        })
            .then(response => response.json())
            .then(data => {
                if (data.error) {
                    alert(data.error);
                } else {
                    //set enable_polling attribute to True
                    const regulationDiv = document.querySelector(`.regulation-div[regulation_id="${reg_id}"]`);
                    const summaryDiv = regulationDiv.querySelector(".regulation-content .regulation-summary");
                    if (summaryDiv)
                        summaryDiv.setAttribute("enable_polling", "True");
                    checkPollingRegulation(regulationDiv)
                    alert('Test started for all devices!');
                }
            })
            .catch(error => {
                alert('Error starting test: ' + error);
            });
    }

    // Function to delete a regulation (only for custom)
    function deleteRegulation(){
        const regId = this.value || this.closest(".regulation-div").getAttribute("regulation_id");
        let reg_div = this.closest(".regulation-div");
        if (!reg_div) {
            reg_div = document.querySelector(`.regulation-div[regulation_id="${regId}"]`);
        }
        if (!regId) {
            console.log("No regulation_id found for delete button.");
            return;
        }
        if (confirm("Are you sure you want to delete this regulation?")) {
            fetch(`/delete_regulation?regulation_id=${regId}`, {
                method: 'GET',
            })
                .then(response => response.json())
                .then(data => {
                    if (data.result === "success") {
                        //location.reload();
                        if (pollingIntervals[regId]) {
                            clearInterval(pollingIntervals[regId]);
                            delete pollingIntervals[regId];
                        }
                        // Remove the closest regulation-div from the DOM
                        reg_div.remove();

                    } else {
                        alert(data.error|| 'Error deleting regulation.');
                    }
                })
                .catch(error => {
                    alert('Error deleting regulation: ' + error);
                });
        }
    }

    // Function to handle the regulation toggle (checkbox)
    function handleRegulationToggle() {
        //take the element to toggle the visibility: the closest div with class regulation-content
        regulationDivDynamic = this.closest('.regulation-div').querySelector('.regulation-content-dynamic');
        if (this.checked) {
            regulationDivDynamic.classList.remove('hide');
        } else {
            regulationDivDynamic.classList.add('hide');
        }
        checkPollingRegulation(this.closest('.regulation-div'))
    }

    // Function to toggle the display of additional devices
    function toggleDevices() {
        // Get all additional devices and toggle their display (additional devices are those with class additional-device under the closest ul)
        //const closestUl = this.closest('ul');
        const additionalDevices = this.closest('.sezione-switch').querySelectorAll('.additional-device');
        const toggleLabel = this.querySelector('.toggle-label');
        const isActive = this.classList.toggle('active');
        additionalDevices.forEach(device => {
            device.style.display = isActive ? 'flex' : 'none';
        });
        toggleLabel.textContent = isActive ? "Show less" : "Show more";
    }

});