function checkStatus(input) {
    const input_info = String(input.id).split('-')
    
    const input_column = input_info[2]
    const review_id = Number(input_info[1])

    let status_element = document.getElementById('r-status-' + review_id)
    let display_order = document.getElementById('r-' + review_id + '-display_order').value
    let okay_columns = ['display_order', 'content_title', 'content_desc', 'review_text']
    console.log(input_column)
    if (okay_columns.includes(input_column)) {
        console.log('running')
        let has_img = false
        let file_inputs = document.getElementsByClassName('has_img')

        for (i = 0; i < file_inputs.length; i++) {
            let element = file_inputs[i]
            console.log(element.id)
            if (('r-' + review_id + '-review_image') == element.id) {
                has_img = true
            }
        }
        console.log('HAS IMG: ', has_img)
        console.log('DISP ORDER: ', display_order)
        if (display_order == 0) {
            console.log('Review hidden!')
            status_element.innerHTML = 'Hidden'
            status_element.style.color = 'rgb(172, 178, 232)'
        } else {
            let vals = []
            vals[0] = String(document.getElementById('r-' + review_id + '-content_title').value).trim()
            vals[1] = String(document.getElementById('r-' + review_id + '-content_desc').value).trim()
            vals[2] = String(document.getElementById('r-' + review_id + '-review_text').value).trim()
            if (vals[0] && vals[1] && vals[2]) {
                if (has_img) {
                    console.log('OK!')
                    status_element.innerHTML = 'Okay'
                    status_element.style.color = 'rgb(172, 232, 180)'
                } else {
                    status_element.innerHTML = 'Missing Image'
                    status_element.style.color = 'rgb(232, 201, 172)'
                }
            } else {
                status_element.innerHTML = 'Missing Content'
                status_element.style.color = 'rgb(232, 172, 183)'
            }
        }
    }
}

var calledTimeMillis = 0


async function updateStatusChip(column_name) {
    console.log('called!')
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

async function changeDebug(input) {

    checkStatus(input)



    // Check if it's the specific file input
    console.log('Input changed! ID: ' + input.id)

    if (input.type === 'file') {
        console.log("File input changed:", input.id);

        const file = input.files[0]; // Get the first file selected
        if (!file) {
            console.log("No file selected.");
            return;
        }

        // 1. Create FormData to send the file
        const formData = new FormData();
        // The first argument 'file' is the key the server will use to find the file
        formData.append('file', file, file.name); 

        try {
            // 4. Send the FormData
            const res = await fetch(window.location.origin + "/reviews/edit/"+ input.id + "/update", {
                method: "POST",
                body: formData,
                credentials: "same-origin"
                // As you correctly noted, do NOT set Content-Type
            });

            if (!res.ok) {
                console.error("Request failed:", res.status, res.statusText);
                alert('Request failed:', res.status, res.statusText)
                return;
            }

            const data = await res.json().catch(() => null);
            console.log("Response JSON:", data);
            alert('Files uploaded successfully! Refreshing page...')
            location.reload()

        } catch (err) {
            console.error("Fetch error:", err);
            alert('Error when uploading files:\n' + string(err))
        }
    } else {
        // This is the original logic for all other 'edit-input' elements
        console.log("Standard input changed:", input.id);
        console.log(input.value);
        try {
            const res = await fetch(window.location.origin + "/reviews/edit/" + input.id + "/update", {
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
        if (String(input.id).split('-')[2] == 'display_order') {
            checkStatus(input)
        }
    }
}

// Attach listeners after the window loads.
window.addEventListener('load', initChangeListeners);