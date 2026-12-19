// hamburger, only matters on phones. it's a real button now so keyboard folks can open it too
const menuIcon = document.querySelector(".menuIcon");
const navMenu = document.querySelector(".navMenu");

function menuFunc(open) {
	menuIcon.classList.toggle("active", open);
	navMenu.classList.toggle("active", open);
	menuIcon.setAttribute("aria-expanded", open);
}
menuIcon.addEventListener("click", () => menuFunc(!menuIcon.classList.contains("active")));
document.querySelectorAll(".navItem").forEach(n => n.addEventListener("click", () => menuFunc(false)));
document.addEventListener("keydown", e => { if (e.key === "Escape") menuFunc(false); });

// the theme itself is set by the tiny script in <head> (so no flashbang), this just flips it on click
document.getElementById("dark-mode-toggle").addEventListener("click", () => {
	const newTheme = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
	document.documentElement.setAttribute("data-theme", newTheme);
	try { localStorage.setItem("theme", newTheme); } catch (e) {}
});

document.addEventListener('DOMContentLoaded', function() {
    const toc = document.getElementById('toc');
    if (!toc) return;  // not a blog page, nothing to do
    const subHeads1 = document.querySelectorAll('.subHead-1');

    subHeads1.forEach(function(subHead1) {
        const li1 = document.createElement('li');
        li1.classList.add('toc-itemo', 'tocSick');
        const tocToggler = document.createElement('span');
        tocToggler.textContent = '[x]';
        tocToggler.classList.add('tocToggler');
        li1.appendChild(tocToggler);
        const a1 = document.createElement('a');
        a1.href = '#' + subHead1.id;
        a1.textContent = subHead1.textContent;
        li1.appendChild(a1);
        const subHeads2listo = document.createElement('ul');
        subHeads2listo.classList.add('toc-listo');
        let nextElement = subHead1.nextElementSibling;
        
        while (nextElement && !nextElement.classList.contains('subHead-1')) {
            if (nextElement.classList.contains('subHead-2')) {
                const li2 = document.createElement('li');
                li2.classList.add('toc-itemo', 'tocSick');
                const tocToggler2 = document.createElement('span');
                tocToggler2.textContent = '[x]';
                tocToggler2.classList.add('tocToggler');
                li2.appendChild(tocToggler2);
                const a2 = document.createElement('a');
                a2.href = '#' + nextElement.id;
                a2.textContent = nextElement.textContent;
                li2.appendChild(a2);
                const subHeads3listo = document.createElement('ul');
                subHeads3listo.classList.add('toc-listo');
                let nextSubElement = nextElement.nextElementSibling;
                
                while (nextSubElement && !nextSubElement.classList.contains('subHead-1') && !nextSubElement.classList.contains('subHead-2')) {
                    if (nextSubElement.classList.contains('subHead-3')) {
                        const li3 = document.createElement('li');
                        li3.classList.add('toc-itemo');
                        const tocToggler3 = document.createElement('span');
                        tocToggler3.textContent = '[]';
                        tocToggler3.classList.add('tocToggler');
                        li3.appendChild(tocToggler3);
                        const a3 = document.createElement('a');
                        a3.href = '#' + nextSubElement.id;
                        a3.textContent = nextSubElement.textContent;
                        li3.appendChild(a3);
                        subHeads3listo.appendChild(li3);
                    }
                    nextSubElement = nextSubElement.nextElementSibling;
                }
                
                if (subHeads3listo.children.length > 0) {
                    li2.appendChild(subHeads3listo);
                } else {
                    tocToggler2.textContent = '[]';
                }
                
                subHeads2listo.appendChild(li2);
            }
            nextElement = nextElement.nextElementSibling;
        }
        
        if (subHeads2listo.children.length > 0) {
            li1.appendChild(subHeads2listo);
        } else {
            tocToggler.textContent = '[]';
        }
        toc.appendChild(li1);
    });

    document.querySelectorAll('.tocToggler').forEach(function(icon) {
        icon.addEventListener('click', function(event) {
            event.stopPropagation();
            const tocItem = this.parentNode;
            const subList = tocItem.querySelector('.toc-listo');
            
            if (subList) {
                if (subList.style.display === 'block') {
                    subList.style.display = 'none';
                    this.textContent = '[]';
                } else {
                    subList.style.display = 'block';
                    this.textContent = '[x]';
                }
            } else {
                this.textContent = this.textContent === '[]' ? '[x]' : '[]';
            }
        });
    });
});
