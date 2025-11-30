async function updateStatusChip(column_name) {
    const statusChipContainer = document.getElementById('save-status-container')
    statusChipContainer.style.transition = 'none'
    document.getElementById('save-status-column').innerHTML = column_name
    statusChipContainer.style.opacity = 1
    setTimeout(function() {
        if (calledTimeMillis <= Date.now() - 1000) {
            statusChipContainer.style.transition = '1s opacity'
            statusChipContainer.style.opacity = 0
        }
    }, 1000)
}
var calledTimeMillis = 0

async function changeDebug(input) {

    // Check if it's the specific file input
    console.log('Input changed! ID: ' + input.id)

    {
        // This is the original logic for all other 'edit-input' elements
        console.log("Standard input changed:", input.id);
        console.log(input.value);
        try {
            const res = await fetch(window.location.origin + "/reading/edit/update/" + input.id, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json; charset=UTF-8"
                },
                body: JSON.stringify({
                    "value": String(input.value).trim()
                }),
                credentials: "same-origin"
            });

            if (!res.ok) {
                console.error("Request failed:", res.status, res.statusText);
                return;
            }

            const data = await res.json().catch(() => null);
            console.log("Response JSON:", data);
            console.log(data['column_name'])
            updateStatusChip(data['column_name']);
        } catch (err) {
            console.error("Fetch error:", err);
        }
    }
    
}

async function initChangeListeners() {
    var inputs = document.getElementsByClassName('auto-update');
    var input;
    for (var i = 0; i < inputs.length; i++) {
        input = inputs[i];
        input.addEventListener('change', async function (ev) { changeDebug(ev.target); });
    }
}

// Attach listeners after the window loads.
window.addEventListener('load', initChangeListeners);