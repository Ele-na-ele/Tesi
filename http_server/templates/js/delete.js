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