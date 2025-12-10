function checkStatus(input) {
    const input_info = String(input.id).split('-')
    
    
    const input_column = input_info[3]
    const project_id = Number(input_info[1])
    
    const dir_name = document.getElementById('dir_name-' + project_id).innerHTML
    console.log('DIR NAME. ' + dir_name)

    let status_element = document.getElementById('p-status-' + project_id)
    let display_order = document.getElementById('p-' + project_id + '-' + dir_name + '-display_order').value
    let okay_columns = ['display_order', 'project_name', 'project_desc']
    console.log(input_column)
    if (okay_columns.includes(input_column)) {
        console.log('running')
        let has_img = false
        let file_inputs = document.getElementsByClassName('has_img')

        for (i = 0; i < file_inputs.length; i++) {
            let element = file_inputs[i]
            console.log(element.id)
            if (('p-' + project_id + '-' + dir_name + '-project_files') == element.id) {
                has_img = true
            }
        }
        console.log('HAS IMG: ', has_img)
        console.log('DISP ORDER: ', display_order)
        if (display_order == 0) {
            console.log('Project hidden!')
            status_element.innerHTML = 'Hidden'
            status_element.style.color = 'rgb(172, 178, 232)'
        } else {
            let vals = []
            vals[0] = String(document.getElementById('p-' + project_id + '-' + dir_name + '-project_name').value).trim()
            vals[1] = String(document.getElementById('p-' + project_id + '-' + dir_name + '-project_desc').value).trim()
            if (vals[0] && vals[1]) {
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
    calledTimeMillis = Date.now()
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

        // 1. Check if any files are selected
        if (!input.files || input.files.length === 0) {
            console.log("No files selected.");
            return;
        }

        // 2. Create FormData
        const formData = new FormData();
        let formDataSize = 0;

        // 3. Use a 'for...of' loop to iterate over the FileList
        for (const file of input.files) {
            // Append each file with the SAME key ('files').
            // The server will see this as a list of files.
            // We pass file.name as the third argument to ensure the server
            // gets the original filename, which you wanted.
            formData.append('files', file, file.name);
            formDataSize += file.size
            console.log(`Appending file: ${file.name} with size ${file.size}`);
        }

        if (formDataSize >= 100 * 1024 * 1024 * 2) { // max file size = 200 MB
            alert('Cannot upload project with file size > 200 MB.')
            return
        }
        

        try {
            // 4. Send the FormData
            const res = await fetch(window.location.origin + "/projects/edit/"+ input.id + "/update", {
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
            alert('Files uploaded successfully! Reloading page...')
            location.reload()

        } catch (err) {
            console.error("Fetch error:", err);
            alert('Error when uploading files:\n' + string(err))
        }
    } else {
        // This is the original logic for all other 'edit-input' elements
        console.log("Standard input changed:", input.id, '- column name:', input.id.split('-')[3]);
        if (input.id.split('-')[3] == 'has_demo') {
            var val = input.checked
        } else {
            var val = input.value
        }
        console.log("Value:", val);

        try {
            const res = await fetch(window.location.origin + "/projects/edit/" + input.id + "/update", {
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
        if (String(input.id).split('-')[3] == 'display_order') {
            checkStatus(input)
        }
    }
}

// Attach listeners after the window loads.
window.addEventListener('load', initChangeListeners);