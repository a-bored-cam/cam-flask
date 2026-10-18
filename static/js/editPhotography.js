var calledTimeMillis = 0

async function updateStatusChip(column_name) {
    console.log('called!')
    const statusChipContainer = document.getElementById('save-status-container')
    statusChipContainer.style.transition = 'none'
    document.getElementById('save-status-column').innerHTML = column_name
    statusChipContainer.style.opacity = 1
    calledTimeMillis = Date.now()
    setTimeout(function() {
        if (calledTimeMillis <= Date.now() - 1000) {
            statusChipContainer.style.transition = '1s opacity'
            statusChipContainer.style.opacity = 0
        }
    }, 1000)
}

async function changeDebug(input) {

    // Check if it's the specific file input
    console.log('Input changed! ID: ' + input.id)

    {
        // This is the original logic for all other 'edit-input' elements
        console.log("Standard input changed:", input.id, '- column name:', input.id.split('-')[2]);
        if (input.tagName === 'INPUT' && input.type === 'checkbox') {
            var val = input.checked
            let collection_id = input.id.split('-')[2]
            let photoCountVal = parseInt(document.getElementById('photo-count_' + collection_id).textContent)
            console.log('photo-count_' + collection_id)
            console.log(photoCountVal)
            other_photo_counts = document.getElementsByClassName('other-photo-count_' + collection_id)
            if (input.checked) {
                document.getElementById('photo-count_' + collection_id).textContent = photoCountVal + 1
                for (i = 0; i < other_photo_counts.length; i++) {
                    other_photo_counts[i].textContent = `(${photoCountVal + 1})`
                }
            } else {
                document.getElementById('photo-count_' + collection_id).textContent = photoCountVal - 1
                for (i = 0; i < other_photo_counts.length; i++) {
                    other_photo_counts[i].textContent = `(${photoCountVal - 1})`
                }
            }
        } else if (input.name == 'type-select') {
            var val = input.value
            var link_id = input.id.replace('-type', '-edit_custom_link')
            console.log(link_id, val)
            if (val == 'custom') {
                document.getElementById(link_id).style.display = 'block'
                selectors = document.getElementsByClassName(input.id.replace('-type', '-img_collection_input'))
                console.log(selectors)
                for (i = 0; i < selectors.length; i++) {
                    selectors[i].labels[0].style.opacity = 0.5
                    selectors[i].setAttribute('disabled', '')
                }
            } else {
                document.getElementById(link_id).style.display = 'none'
                selectors = document.getElementsByClassName(input.id.replace('-type', '-img_collection_input'))
                for (i = 0; i < selectors.length; i++) {
                    console.log(selectors[i].labels[0])
                    selectors[i].labels[0].style.opacity = 1
                    selectors[i].removeAttribute('disabled')
                }
            }
        } else {
            var val = input.value
        }
        console.log("Value:", val);

        try {
            const res = await fetch(window.location.origin + "/photography/edit/update/" + input.id, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json; charset=UTF-8"
                },
                body: JSON.stringify({
                    "value": String(val).trim()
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
            if (data['column_name'] == 'Row type') window.location.reload()
            updateStatusChip(data['column_name'])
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
        if (String(input.id).split('-')[3] == 'display_order') {
            checkStatus(input)
        }
    }
}

// Attach listeners after the window loads.
window.addEventListener('load', initChangeListeners);