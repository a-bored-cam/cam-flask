// Function to update the --cw variable
async function updateElementSizes() {
    const pageSize = window.innerWidth;
    if (pageSize >= 850) {
        console.log('MEDIUM');
        document.documentElement.style.setProperty('--nav-size', `55px`);

        document.documentElement.style.setProperty('--m-sma', `7px`);
        document.documentElement.style.setProperty('--m-med', `16px`);
        document.documentElement.style.setProperty('--m-lar', `26px`);

        document.documentElement.style.setProperty('--btt-size', `45px`);

        document.documentElement.style.setProperty('--border-thickness', `2px`);

        document.documentElement.style.setProperty('--landing-height', `calc(100svh - var(--nav-size))`);

        document.documentElement.style.setProperty('--footer-height', `80px`);

    } else {
        console.log('SMALL');
        document.documentElement.style.setProperty('--nav-size', `55px`);

        document.documentElement.style.setProperty('--m-sma', `6px`);
        document.documentElement.style.setProperty('--m-med', `14px`);
        document.documentElement.style.setProperty('--m-lar', `22px`);

        document.documentElement.style.setProperty('--btt-size', `40px`);

        document.documentElement.style.setProperty('--border-thickness', `2px`);

        document.documentElement.style.setProperty('--landing-height', `800px`);

        document.documentElement.style.setProperty('--footer-height', `50px`);
    }
}

window.addEventListener('resize', updateElementSizes);

window.addEventListener('load', updateElementSizes);
window.addEventListener('load', hideBlackout);

async function hideBlackout() {
    const pathname = location.pathname
    const href = location.href
    if (
        (pathname == '/reading') ||
        (pathname == '/reviews')
    ) {
        document.querySelector('.back-button').style.setProperty('display', 'flex')
        document.querySelector('.back-button').href = '/other'
    } 
    else if (
        (pathname == '/launches')
    ) {
        document.querySelector('.back-button').style.setProperty('display', 'flex')
        document.querySelector('.back-button').href = '/rocketry'
    } 
    
    else if (
        (pathname.startsWith('/projects/')) && (pathname.endsWith('/demo'))
    ) {
        document.querySelector('.back-button').style.setProperty('display', 'flex')
        document.querySelector('.back-button').href = '/projects'
    }

    else if (
        pathname.startsWith('/photography/edit/custom-collection')
    ) {
        document.querySelector('.back-button').style.setProperty('display', 'flex')
        document.querySelector('.back-button').href = '/photography/edit'
    }

    else if (
        pathname.startsWith('/photography/')
    ) {
        document.querySelector('.back-button').style.setProperty('display', 'flex')
        document.querySelector('.back-button').href = '/photography'
    }
    
    else if (
        (pathname.split('/')[1] == 'projects' && pathname.split('/')[2]) || 
        (pathname.split('/')[1] == 'launches' && pathname.split('/')[2].startsWith('launch-')) ||
        (pathname == '/launches/edit') ||
        (pathname == '/reading/edit') ||
        (pathname == '/reviews/edit') ||
        (pathname == '/photography/edit')
    ) {
        console.log('/' + location.pathname.split('/')[1])
        document.querySelector('.back-button').style.setProperty('display', 'flex')
        document.querySelector('.back-button').href = '/' + location.pathname.split('/')[1]
    } else {
    }
    document.querySelector('.blackout').style.setProperty('opacity', '0');
    // document.querySelector('.nav-bar-container').style.setProperty('opacity', '1')
    // console.log(document.querySelector('.blackout').style.getPropertyValue('opacity'))
}

// Hamburger menu dropdown logic
const hamburger = document.getElementById('hamburger-menu');
const dropdown = document.getElementById('dropdown-menu');

async function closeDropdown() {
    dropdown.classList.remove('open');
    if (hamburger) hamburger.classList.remove('open');
    document.body.style.overflow = '';
}

async function openDropdown() {
    dropdown.classList.add('open');
    if (hamburger) hamburger.classList.add('open');
    document.body.style.overflow = 'hidden';
}

if (hamburger && dropdown) {
    hamburger.addEventListener('click', (e) => {
        e.stopPropagation();
        if (dropdown.classList.contains('open')) {
            closeDropdown();
        } else {
            openDropdown();
        }
    });

    document.addEventListener('click', (e) => {
        if (dropdown.classList.contains('open') && !dropdown.contains(e.target) && e.target !== hamburger) {
            closeDropdown();
        }
    });

    dropdown.querySelectorAll('a').forEach(link => {
        link.addEventListener('click', closeDropdown);
    });
    window.addEventListener('resize', () => {
        const navSize = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--hamburger-size'), 10) || 0;
        if (window.innerWidth > navSize) closeDropdown();
    });
}

// Ensure dropdown menu starts closed on page load
window.addEventListener('DOMContentLoaded', () => {
    const dropdown = document.getElementById('dropdown-menu');
    if (dropdown) dropdown.classList.remove('open');
});

// Accessibility: Make nav links not tabbable when nav is hidden (mobile)
async function updateNavTabbing() {
  var navItems = document.querySelectorAll('.nav-items .nav-link');
  var navItemsElem = document.querySelector('.nav-items');
  if (!navItemsElem) return;
  var navItemsVisible = window.getComputedStyle(navItemsElem).display !== 'none';
  navItems.forEach(async function(link) {
    if (navItemsVisible) {
      link.removeAttribute('tabindex');
    } else {
      link.setAttribute('tabindex', '-1');
    }
  });
}
window.addEventListener('DOMContentLoaded', updateNavTabbing);
window.addEventListener('resize', updateNavTabbing);




