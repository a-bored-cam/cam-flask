
// Synchronous request so the rest of the script runs only after we have the status.
// Note: synchronous XHR blocks the main thread; use only if you must ensure ordering.
(async function() {
    async function fetchLoginStatus() {
        try {
            const res = await fetch('/get-login-status', { credentials: 'same-origin' });
            if (res.ok) {
                const json = await res.json();
                // Support both possible key formats from the server
                const resolvedStatus = (json['login-status'] !== undefined) ? json['login-status']
                                   : (json['login_status'] !== undefined) ? json['login_status']
                                   : (json.login !== undefined) ? json.login
                                   : false;

                out = { 'login-status': resolvedStatus, 'login_status': resolvedStatus };
                // expose a global variable the rest of the code expects
                window.login_status = resolvedStatus;
                console.log('Login status (async):', resolvedStatus);
            } else {
                console.error('Failed to fetch login status, status:', res.status);
                window.login_status = false;
                out = { 'login-status': false, 'login_status': false };
            }
        } catch (err) {
            console.error('Error fetching login status:', err);
            window.login_status = false;
            out = { 'login-status': false, 'login_status': false };
        }
    }

    await fetchLoginStatus();

    console.log('Login Status: ', window.login_status);


    const redirect_pathname = window.location.pathname;
    const redirect_search = window.location.search;

    const redirect_path = '?redirect-path=' + redirect_pathname + redirect_search;
    console.log(redirect_path);

    const logTextSpan = document.getElementById ('log-text-span');
    const footerLoginLink = document.getElementById('footer-login-link');

    const footerEditLink = document.getElementById('footer-edit-link');

    if (logTextSpan && footerLoginLink) {
        if (window.login_status) {
            logTextSpan.textContent = 'Log Out';
            footerLoginLink.href = '/logout' + redirect_path;
            console.log(window.location.pathname.split('/')[1])
            footerEditLink.href = window.location.origin + '/' + window.location.pathname.split('/')[1] + '/edit';
            footerLoginLink.style.visibility = 'visible';
            if (
                window.location.pathname == '/launches' || 
                window.location.pathname == '/projects' || 
                window.location.pathname == '/reviews'  || 
                window.location.pathname == '/reading' || 
                window.location.pathname.startsWith('/photography')
            ) 
            {
                footerEditLink.style.visibility = 'visible';
            }
        } else {
            logTextSpan.textContent = 'Log In';
            footerLoginLink.href = '/login' + redirect_path;
            footerLoginLink.style.visibility = 'visible';
            footerEditLink.style.visibility = 'hidden';
        }
    } else {
        console.warn('Login UI elements not found.');
    }
})();