let currentUser = null;
let selectedTour = null;

const statusEl = document.getElementById("status");
const authStateEl = document.getElementById("auth-state");
const loginForm = document.getElementById("login-form");
const logoutBtn = document.getElementById("logout-btn");
const createSection = document.getElementById("create-section");
const createForm = document.getElementById("create-form");
const filterForm = document.getElementById("filter-form");
const resetFilterBtn = document.getElementById("reset-filter-btn");
const toursListEl = document.getElementById("tours-list");

const detailSection = document.getElementById("detail-section");
const detailTitleEl = document.getElementById("detail-title");
const detailMetaEl = document.getElementById("detail-meta");
const deleteTourBtn = document.getElementById("delete-tour-btn");
const editForm = document.getElementById("edit-form");
const bookingsListEl = document.getElementById("bookings-list");
const bookingForm = document.getElementById("booking-form");

function getCookie(name) {
    const parts = document.cookie.split(";").map((s) => s.trim());
    for (const part of parts) {
        if (part.startsWith(`${name}=`)) {
            return decodeURIComponent(part.slice(name.length + 1));
        }
    }
    return null;
}

function setStatus(message) {
    statusEl.textContent = message || "";
}

function formatApiError(status, data) {
    if (data && typeof data.detail === "object" && data.detail?.error) {
        return `${data.detail.error} (${status})`;
    }
    if (data && typeof data.detail === "string") {
        return `${data.detail} (${status})`;
    }
    if (data && typeof data.error === "string") {
        return `${data.error} (${status})`;
    }
    if (status === 400) return "Некорректный запрос (400)";
    if (status === 401) return "Требуется вход в систему (401)";
    if (status === 403) return "Доступ запрещён или неверный CSRF-токен (403)";
    if (status === 404) return "Запись не найдена (404)";
    return `Ошибка (${status})`;
}

async function apiFetch(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = new Headers(options.headers || {});

    if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
        const csrf = getCookie("csrf_token");
        if (csrf) headers.set("X-CSRF-Token", csrf);
    }

    const res = await fetch(url, {
        ...options,
        method,
        headers,
        credentials: "same-origin",
    });

    if (res.status === 204) return null;

    let data = null;
    if ((res.headers.get("content-type") || "").includes("application/json")) {
        data = await res.json();
    }

    if (!res.ok) {
        throw new Error(formatApiError(res.status, data));
    }
    return data;
}

function syncAuthUI() {
    const authed = Boolean(currentUser);
    createSection.hidden = !authed;
    logoutBtn.hidden = !authed;
    bookingForm.hidden = !authed;
    authStateEl.textContent = authed
        ? `${currentUser.email}${currentUser.is_admin ? " (admin)" : ""}`
        : "Не авторизован";

    const canEdit =
        authed &&
        selectedTour &&
        (currentUser.is_admin || currentUser.id === selectedTour.owner_id);

    editForm.hidden = !canEdit;
    deleteTourBtn.hidden = !canEdit;
}

async function loadMe() {
    try {
        currentUser = await apiFetch("/api/auth/me");
    } catch {
        currentUser = null;
    }
    syncAuthUI();
}

async function loadTours(q = "") {
    const qs = q ? `?q=${encodeURIComponent(q)}` : "";
    const tours = await apiFetch(`/api/tours${qs}`);
    toursListEl.replaceChildren();

    for (const tour of tours) {
        const li = document.createElement("li");
        const info = document.createElement("span");
        info.textContent = `${tour.country} — ${tour.date_in}..${tour.date_out}, мест: ${tour.places}, ${tour.price}`;

        const openBtn = document.createElement("button");
        openBtn.type = "button";
        openBtn.className = "emerald";
        openBtn.textContent = "Открыть";
        openBtn.addEventListener("click", () => openTour(tour.id));

        li.append(info, openBtn);
        toursListEl.appendChild(li);
    }
}

async function openTour(id) {
    setStatus("");
    try {
        const tour = await apiFetch(`/api/tours/${id}`);
        selectedTour = tour;

        detailSection.hidden = false;
        detailTitleEl.textContent = tour.country;
        detailMetaEl.textContent = `Даты: ${tour.date_in} — ${tour.date_out} | Мест: ${tour.places} | Цена: ${tour.price}`;

        editForm.elements.country.value = tour.country;
        editForm.elements.date_in.value = tour.date_in;
        editForm.elements.date_out.value = tour.date_out;
        editForm.elements.places.value = tour.places;
        editForm.elements.price.value = tour.price;

        syncAuthUI();
        await loadBookings(tour.id);
    } catch (err) {
        setStatus(err.message);
    }
}

async function loadBookings(tourId) {
    bookingsListEl.replaceChildren();
    if (!currentUser) {
        const li = document.createElement("li");
        li.textContent = "Войдите, чтобы увидеть список бронирований.";
        bookingsListEl.appendChild(li);
        return;
    }

    try {
        const bookings = await apiFetch(`/api/tours/${tourId}/bookings`);
        if (!bookings.length) {
            const li = document.createElement("li");
            li.textContent = "Бронирований пока нет.";
            bookingsListEl.appendChild(li);
            return;
        }

        for (const b of bookings) {
            const li = document.createElement("li");
            const text = document.createElement("span");
            text.textContent = `#${b.id} — мест: ${b.places}`;

            const delBtn = document.createElement("button");
            delBtn.type = "button";
            delBtn.className = "danger";
            delBtn.textContent = "Удалить";
            delBtn.addEventListener("click", async () => {
                try {
                    await apiFetch(`/api/tours/${tourId}/bookings/${b.id}`, { method: "DELETE" });
                    await loadBookings(tourId);
                } catch (err) {
                    setStatus(err.message);
                }
            });

            li.append(text, delBtn);
            bookingsListEl.appendChild(li);
        }
    } catch (err) {
        const li = document.createElement("li");
        li.textContent = err.message;
        bookingsListEl.appendChild(li);
    }
}

loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    setStatus("");
    const body = new URLSearchParams({
        username: loginForm.elements.username.value,
        password: loginForm.elements.password.value,
    });

    try {
        await apiFetch("/api/auth/login", {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body,
        });
        await loadMe();
        await loadTours(filterForm.elements.q.value.trim());
        if (selectedTour) await openTour(selectedTour.id);
    } catch (err) {
        setStatus(err.message);
    }
});

logoutBtn.addEventListener("click", async () => {
    setStatus("");
    try {
        await apiFetch("/api/auth/logout", { method: "POST" });
    } finally {
        currentUser = null;
        syncAuthUI();
        if (selectedTour) await loadBookings(selectedTour.id);
    }
});

createForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    setStatus("");
    const payload = {
        country: createForm.elements.country.value.trim(),
        date_in: createForm.elements.date_in.value,
        date_out: createForm.elements.date_out.value,
        places: Number(createForm.elements.places.value),
        price: Number(createForm.elements.price.value),
    };

    try {
        const created = await apiFetch("/api/tours", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        createForm.reset();
        await loadTours(filterForm.elements.q.value.trim());
        await openTour(created.id);
    } catch (err) {
        setStatus(err.message);
    }
});

editForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!selectedTour) return;
    setStatus("");
    const payload = {
        country: editForm.elements.country.value.trim(),
        date_in: editForm.elements.date_in.value,
        date_out: editForm.elements.date_out.value,
        places: Number(editForm.elements.places.value),
        price: Number(editForm.elements.price.value),
    };

    try {
        await apiFetch(`/api/tours/${selectedTour.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        await loadTours(filterForm.elements.q.value.trim());
        await openTour(selectedTour.id);
    } catch (err) {
        setStatus(err.message);
    }
});

deleteTourBtn.addEventListener("click", async () => {
    if (!selectedTour) return;
    setStatus("");
    try {
        await apiFetch(`/api/tours/${selectedTour.id}`, { method: "DELETE" });
        selectedTour = null;
        detailSection.hidden = true;
        await loadTours(filterForm.elements.q.value.trim());
    } catch (err) {
        setStatus(err.message);
    }
});

bookingForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!selectedTour) return;
    setStatus("");
    try {
        await apiFetch(`/api/tours/${selectedTour.id}/bookings`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ places: Number(bookingForm.elements.places.value) }),
        });
        bookingForm.reset();
        await loadBookings(selectedTour.id);
    } catch (err) {
        setStatus(err.message);
    }
});

filterForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    setStatus("");
    try {
        await loadTours(filterForm.elements.q.value.trim());
    } catch (err) {
        setStatus(err.message);
    }
});

resetFilterBtn.addEventListener("click", async () => {
    filterForm.elements.q.value = "";
    setStatus("");
    try {
        await loadTours("");
    } catch (err) {
        setStatus(err.message);
    }
});

(async () => {
    await loadMe();
    try {
        await loadTours("");
    } catch (err) {
        setStatus(err.message);
    }
})();