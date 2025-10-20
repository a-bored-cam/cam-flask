async function changeDebug(input) {
    console.log(input.id)
    console.log(input.value)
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
async function initChangeListeners() {
    var inputs = document.getElementsByClassName('edit-input')
    var input
    for (var i = 0; i < inputs.length; i++) {
        input = inputs[i]

        // pass a function reference that calls changeDebug with the input element
        input.addEventListener('change', function (ev) { changeDebug(ev.target); });
    }
}

// Attach listeners after the window loads. Pass the function, don't call it here.
window.addEventListener('load', initChangeListeners);
