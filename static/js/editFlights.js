async function changeDebug(input) {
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
            // 2. Send the FormData
            const res = await fetch(window.location.origin + "/launches/edit/update/" + input.id, {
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

        } catch (err) {
            console.error("Fetch error:", err);
        }

    } else {
        // This is the original logic for all other 'edit-input' elements
        console.log("Standard input changed:", input.id);
        console.log(input.value);
        try {
            const res = await fetch(window.location.origin + "/launches/edit/update/" + input.id, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json; charset=UTF-8"
                },
                body: JSON.stringify({
                    "value": input.value
                }),
                credentials: "same-origin"
            });

            if (!res.ok) {
                console.error("Request failed:", res.status, res.statusText);
                return;
            }

            const data = await res.json().catch(() => null);
            console.log("Response JSON:", data);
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

        // This event listener setup is correct and will pass the triggering element
        input.addEventListener('change', async function (ev) { changeDebug(ev.target); });
    }
}

// Attach listeners after the window loads.
window.addEventListener('load', initChangeListeners);