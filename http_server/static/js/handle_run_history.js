/*
function old_deleteTest(instanceId) {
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
*/

function deleteTest(instanceId) {
    Swal.fire({
        title: 'Are you sure you want to delete this result?',
        text: "You won't be able to undo this action!",
        icon: 'warning',
        showCancelButton: true,
        confirmButtonColor: '#3085d6',
        cancelButtonColor: '#d33',
        confirmButtonText: 'Yes, delete it!'
    }).then((result) => {
        if (result.isConfirmed) {
            fetch(`/delete_test?instance_id=${instanceId}`, {
                method: 'GET',
            })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        // Remove the row from the table
                        document.getElementById(`test-${instanceId}`).remove();
                        document.getElementById(`details-${instanceId}`).remove();

                        Swal.fire(
                            'Deleted!',
                            'Your result has been deleted.',
                            'success'
                        );
                    } else {
                        Swal.fire(
                            'Error!',
                            'Failed to delete the result. Try again.',
                            'error'
                        );
                    }
                })
                .catch(error => {
                    console.error("Error deleting the result:", error);
                    Swal.fire(
                        'Error!',
                        'An error occurred. Please try again.',
                        'error'
                    );
                });
        }
    });
}


function toggleDetails(instanceId) {
    // Elementi DOM
    const detailsRow = document.getElementById(`details-${instanceId}`);
    const arrow = document.querySelector(`[onclick="toggleDetails('${instanceId}')"] .arrow`);
    const toggleLabel = document.querySelector(`[onclick="toggleDetails('${instanceId}')"] span`);

    // Verifica lo stato corrente
    const isHidden = detailsRow.style.display === "none" || !detailsRow.style.display;

    // Mostra/nascondi i dettagli
    detailsRow.style.display = isHidden ? "table-row" : "none";
    // Rotazione della freccia (toggle della classe .up)
    arrow.classList.toggle("up", isHidden);

    // Cambia il testo del pulsante
    if (toggleLabel) {

        toggleLabel.textContent = isHidden ? "hide details" : "show details";
    }

}