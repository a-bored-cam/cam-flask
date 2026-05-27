function checkStatus(input) {
    const input_info = String(input.id).split('-')
    
    
    const input_column = input_info[3]
    const project_id = Number(input_info[1])
    
    const dir_name = document.getElementById('dir_name-' + project_id).innerHTML
    console.log('DIR NAME. ' + dir_name)

    let status_element = document.getElementById('p-status-' + project_id)
    let display_order = document.getElementById('p-' + project_id + '-' + dir_name + '-display_order').value


    let primary_link = document.getElementById('p-' + project_id + '-' + dir_name + '-primary_link').value
    let primary_link_label = document.getElementById('p-' + project_id + '-' + dir_name + '-primary_link_label').value
    
    let secondary_link = document.getElementById('p-' + project_id + '-' + dir_name + '-secondary_link').value
    let secondary_link_label = document.getElementById('p-' + project_id + '-' + dir_name + '-secondary_link_label').value


    let okay_columns = ['display_order', 'project_name', 'project_desc']
    console.log(input_column)
    if ((okay_columns.includes(input_column) || (input_column.split('_')[1] == 'link'))) {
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
                    if ((primary_link && !primary_link_label) || (secondary_link && !secondary_link_label)) {
                        status_element.innerHTML = 'Missing Link Label'
                        status_element.style.color = 'rgb(232, 172, 183)'
                    } else {
                        console.log('OK!')
                        status_element.innerHTML = 'Okay'
                        status_element.style.color = 'rgb(172, 232, 180)'
                    }
                } else {
                    if (document.getElementById('pl-' + project_id).innerHTML.startsWith("Change")) {
                        if ((primary_link && !primary_link_label) || (secondary_link && !secondary_link_label)) {
                            status_element.innerHTML = 'Missing Link Label'
                            status_element.style.color = 'rgb(232, 172, 183)'
                        } else {
                            status_element.innerHTML = 'No Files (has thumbnail)'
                            status_element.style.color = 'rgba(172, 216, 232, 1)'
                        }
                    } else {
                        status_element.innerHTML = 'Missing Files (& thumbnail)'
                        status_element.style.color = 'rgb(232, 201, 172)'
                    }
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

    if (input.type === 'file' && input.id.endsWith('project_files')) {
        console.log("project File input changed:", input.id);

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
    } else if (input.type === 'file' && input.id.endsWith('fallback_img')) {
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
            // 2. Send the FormData
            const res = await fetch(window.location.origin + "/projects/edit/" + input.id + "/update", {
                method: "POST",
                // 3. DO NOT set the 'Content-Type' header. 
                // The browser will automatically set it to 'multipart/form-data' 
                // with the correct 'boundary' when you use FormData.
                body: formData, 
                credentials: "same-origin"
            });

            if (!res.ok) {
                console.error("Request failed:", res.status, res.statusText);
                return;
            }

            const data = await res.json().catch(() => null);
            console.log("Response JSON:", data);
            location.reload()

        } catch (err) {
            console.error("Fetch error:", err);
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
    
    var primary_checkbox = document.getElementById('primary_checkbox')
    var secondary_checkbox = document.getElementById('secondary_checkbox')
    
    primary_checkbox.addEventListener('change', onDefaultCheckPrimary)
    secondary_checkbox.addEventListener('change', onDefaultCheckSecondary)

    onDefaultCheckPrimary()
    onDefaultCheckSecondary()

    let dir_name = document.getElementById('dir_name')
    dir_name.addEventListener('change', async function () {
        console.log('dn change')
        if (primary_checkbox.checked) {
            primary_link.value = dir_name.value
        }
        if (secondary_checkbox.checked) {
            secondary_link.value = dir_name.value + '/demo'
        }
    })
    
}

// Attach listeners after the window loads.
window.addEventListener('load', initChangeListeners);


async function onDefaultCheckPrimary() {
    console.log('chedek')

    let dir_name = document.getElementById('dir_name')

    let primary_link = document.getElementById('primary_link')
    let primary_link_label = document.getElementById('primary_link_label')

    let primary_checkbox = document.getElementById('primary_checkbox')

    // Store outside the if/else so they persist, or just rely on the element's current state
    if (primary_checkbox.checked) {
        // Use .value instead of .innerHTML for inputs
        window.past_primary_link_val = primary_link.value
        window.past_primary_link_label_val = primary_link_label.value

        console.log(window.past_primary_link_val, window.past_primary_link_label_val)

        // Use readOnly instead of disabled
        primary_link.readOnly = true
        primary_link_label.readOnly = true

        // Optional: add a styling change so it looks disabled
        primary_link.style.opacity = "0.6";
        primary_link_label.style.opacity = "0.6";

        primary_link.value = dir_name.value
        primary_link_label.value = 'View Project Blog'
    } else {
        if (window.past_primary_link_val === undefined) {
            primary_link.value = ""
        } else {
            primary_link.value = window.past_primary_link_val
        }
        if (window.past_primary_link_label_val === undefined) {
            primary_link_label.value = ""
        } else {
            primary_link_label.value = window.past_primary_link_label_val
        }

        // Re-enable editing
        primary_link.readOnly = false
        primary_link_label.readOnly = false
        
        // Remove disabled styling
        primary_link.style.opacity = "1";
        primary_link_label.style.opacity = "1";
    }
}

async function onDefaultCheckSecondary() {
    console.log('chedek 2ndry')

    let dir_name = document.getElementById('dir_name')

    let secondary_link = document.getElementById('secondary_link')
    let secondary_link_label = document.getElementById('secondary_link_label')

    let secondary_checkbox = document.getElementById('secondary_checkbox')

    if (secondary_checkbox.checked) {
        // Use .value instead of .innerHTML
        window.past_secondary_link_val = secondary_link.value
        window.past_secondary_link_label_val = secondary_link_label.value

        console.log(window.past_secondary_link_val, window.past_secondary_link_label_val)

        // Use readOnly instead of disabled
        secondary_link.readOnly = true
        secondary_link_label.readOnly = true

        secondary_link.style.opacity = "0.6";
        secondary_link_label.style.opacity = "0.6";

        secondary_link.value = dir_name.value + '/demo'
        secondary_link_label.value = 'View Project Demo'
    } else {
        if (window.past_secondary_link_val === undefined) {
            secondary_link.value = ""
        } else {
            secondary_link.value = window.past_secondary_link_val
        }
        if (window.past_secondary_link_label_val === undefined) {
            secondary_link_label.value = ""
        } else {
            secondary_link_label.value = window.past_secondary_link_label_val
        }

        secondary_link.readOnly = false
        secondary_link_label.readOnly = false

        secondary_link.style.opacity = "1";
        secondary_link_label.style.opacity = "1";
    }
}