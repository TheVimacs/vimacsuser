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

// copy button on code blocks, one listener for all of them
document.addEventListener("click", e => {
	const btn = e.target.closest(".copybtn");
	if (!btn) return;
	const code = btn.closest(".codebox").querySelector("code").innerText;
	navigator.clipboard.writeText(code).then(
		() => btn.textContent = "copied!",
		() => btn.textContent = "nope :("
	).finally(() => setTimeout(() => btn.textContent = "copy", 1500));
});

// spotify page: ask again every 15s so it follows me from song to song without anyone hitting refresh
const nowBox = document.getElementById("nowplaying");
if (nowBox) {
	let last = null;
	setInterval(() => {
		if (document.hidden) return;  // nobody is looking, don't bother spotify
		fetch(nowBox.dataset.src, { cache: "no-store" })
			.then(r => r.ok ? r.text() : null)
			.then(html => { if (html && html !== last) { nowBox.innerHTML = html; last = html; } })
			.catch(() => {});  // wifi blip, try again next time
	}, 15000);
}

document.addEventListener("DOMContentLoaded", () => {
	const heads = document.querySelectorAll(".subHead-1, .subHead-2, .subHead-3");
	if (!heads.length) return;  // not a blog post, nothing to do

	// table of contents, built straight from the headings. one pass, levels nest by themselves.
	// there are two of them on a post (sidebar for desktop, a dropdown for phones) so this runs once per .toc
	const linkOf = {};  // heading id -> its toc links (one per toc), for the "you are here" highlight below
	document.querySelectorAll(".toc").forEach(toc => {
		const parents = {};  // level -> the last <li> seen at that level, new children go inside it
		heads.forEach(h => {
			const level = +h.className.match(/subHead-(\d)/)[1];
			const li = document.createElement("li");
			li.className = "toc-itemo";
			const toggler = document.createElement("span");
			toggler.className = "tocToggler";
			toggler.textContent = "[]";
			const a = document.createElement("a");
			a.href = "#" + h.id;
			a.textContent = h.textContent;
			li.append(toggler, a);
			(linkOf[h.id] = linkOf[h.id] || []).push(a);

			const parent = parents[level - 1];
			if (!parent) {
				toc.appendChild(li);
			} else {
				let sub = parent.querySelector(":scope > .toc-listo");
				if (!sub) {
					sub = document.createElement("ul");
					sub.className = "toc-listo";
					parent.appendChild(sub);
					// it has kids now, so the [] becomes a real clickable [x]
					const pt = parent.querySelector(":scope > .tocToggler");
					pt.textContent = "[x]";
					pt.tabIndex = 0;
					pt.setAttribute("role", "button");
					pt.setAttribute("aria-expanded", "true");
					const flip = () => {
						const closed = sub.classList.toggle("closed");
						pt.textContent = closed ? "[]" : "[x]";
						pt.setAttribute("aria-expanded", !closed);
					};
					pt.addEventListener("click", flip);
					pt.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip(); } });
				}
				sub.appendChild(li);
			}
			parents[level] = li;
			parents[level + 1] = undefined;
		});
	});

	// picking something in the phone dropdown should close it, or it just sits on top of the section you jumped to
	const mobiletoc = document.querySelector(".mobiletoc");
	if (mobiletoc) mobiletoc.addEventListener("click", e => { if (e.target.closest("a")) mobiletoc.open = false; });

	// "you are here" in the toc while scrolling
	let current = [];
	const spy = new IntersectionObserver(entries => {
		entries.forEach(en => {
			if (!en.isIntersecting) return;
			current.forEach(a => a.classList.remove("current"));
			current = linkOf[en.target.id];
			current.forEach(a => a.classList.add("current"));
		});
	}, { rootMargin: "-130px 0px -70% 0px" });
	heads.forEach(h => spy.observe(h));

	// little # next to every heading so sections can be linked to. after the toc, or the # ends up in the toc text
	heads.forEach(h => {
		const a = document.createElement("a");
		a.className = "anchor";
		a.href = "#" + h.id;
		a.textContent = "#";
		a.setAttribute("aria-label", "Link to this section");
		h.appendChild(a);
	});

	// thin bar at the very top = how much of the post is behind you. back to top button shows up once you're properly down the page
	const progress = document.getElementById("progress");
	const totop = document.getElementById("totop");
	let ticking = false;
	const onScroll = () => {
		ticking = false;
		const max = document.documentElement.scrollHeight - window.innerHeight;
		progress.style.transform = `scaleX(${max > 0 ? Math.min(window.scrollY / max, 1) : 0})`;
		totop.hidden = window.scrollY < 900;
	};
	// scroll fires like crazy, only do the maths once per frame
	window.addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
	totop.addEventListener("click", () => window.scrollTo({ top: 0 }));
	onScroll();
});
