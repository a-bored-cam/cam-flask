// DOES THIS WORK NOWWWWWW

// --- Helper function to prevent default browser behavior ---
function preventDefaults(e) {
    e.preventDefault();
    e.stopPropagation();
}
// --- Helper function to filter files based on 'accept' attribute ---
/**
 * Filters a FileList based on an 'accept' attribute string.
 * @param {FileList} files - The original list of files from the drop event.
 * @param {string} accept - The value of the input's 'accept' attribute.
 * @returns {File[]} - An array of files that match the criteria.
 */
function filterFiles(files, accept) {
    if (!accept) {
        return Array.from(files); // No filter, return all
    }

    // Split the accept string into individual rules (e.g., ".jpg, image/png, video/*")
    const acceptedTypes = accept.split(',').map(type => type.trim().toLowerCase());
    const filteredFiles = [];

    for (const file of files) {
        let matched = false;
        for (const type of acceptedTypes) {
            if (type.startsWith('.')) {
                // Match by file extension
                if (file.name.toLowerCase().endsWith(type)) {
                    matched = true;
                    break;
                }
            } else if (type.endsWith('/*')) {
                // Match by wildcard MIME type (e.g., "image/*")
                const baseType = type.slice(0, -2);
                if (file.type.startsWith(baseType + '/')) {
                    matched = true;
                    break;
                }
            } else {
                // Match by exact MIME type
                if (file.type === type) {
                    matched = true;
                    break;
                }
            }
        }
        
        if (matched) {
            filteredFiles.push(file);
        }
    }
    return filteredFiles;
}

// --- Global setup to prevent browser from opening dropped files ---
['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
    // Add to both body and documentElement for full coverage
    document.body.addEventListener(eventName, preventDefaults, false);
    document.documentElement.addEventListener(eventName, preventDefaults, false);
});
console.log('connect')
// --- Add listeners to all file input labels on the page ---
// We run this on DOMContentLoaded to make sure all elements are available
document.addEventListener('DOMContentLoaded', () => {
    
    console.log('hey, content loaded')
    
    // Find all file inputs
    const fileInputs = document.querySelectorAll('input[type="file"]');
    
    // Create a Set of all associated labels to avoid duplicates
    const labels = new Set();
    
    fileInputs.forEach(input => {
        // Add labels found via input.labels (modern, handles 'for' attribute)
        if (input.labels) {
            input.labels.forEach(lbl => labels.add(lbl));
        }
        
        // Add labels found via .closest() (handles <label><input></label> structure)
        const parentLabel = input.closest('label');
        if (parentLabel) {
            labels.add(parentLabel);
        }
    });

    // --- Attach event listeners to each unique label ---
    labels.forEach(label => {
        // Find the *actual* file input this label controls
        let associatedInput = null;
        if (label.htmlFor) {
            // Case: <label for="file-id">
            associatedInput = document.getElementById(label.htmlFor);
        } else {
            // Case: <label><input type="file"></label>
            associatedInput = label.querySelector('input[type="file"]');
        }

        // If this label isn't for a file input, skip it
        if (!associatedInput || associatedInput.type !== 'file') {
            return;
        }

        // Add highlight class when dragging over the label
        ['dragenter', 'dragover'].forEach(eventName => {
            label.addEventListener(eventName, () => {
                console.log('DRAGGED OVER')
                label.classList.add('drag-over');
            }, false);
        });

        // Remove highlight class when leaving or dropping
        ['dragleave', 'drop'].forEach(eventName => {
            label.addEventListener(eventName, () => {
                console.log('DRAGGED OFF')
                label.classList.remove('drag-over');
            }, false);
        });

        // Handle the actual file drop
        label.addEventListener('drop', function (e) {
            console.log('DROPP')
            // Get the dropped files
            const dt = e.dataTransfer;
            const files = dt.files;

            // Get the 'accept' attribute from this specific input
            const acceptAttr = associatedInput.getAttribute('accept') || '';
            
            // Filter the files based on the 'accept' attribute
            const filteredFiles = filterFiles(files, acceptAttr);

            // We must create a new DataTransfer object to assign the filtered files
            const dataTransfer = new DataTransfer();
            filteredFiles.forEach(file => dataTransfer.items.add(file));

            // Assign the filtered files to our specific file input
            associatedInput.files = dataTransfer.files;

            // Check if this input has the 'auto-update' class
            if (associatedInput.classList.contains('auto-update')) {
                // Manually trigger the 'change' event on the file input
                const changeEvent = new Event('change', { 'bubbles': true });
                associatedInput.dispatchEvent(changeEvent);
            }
            
        }, false);
    });
});