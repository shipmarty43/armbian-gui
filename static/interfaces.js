"use strict";
const labels = {
    cvbs: {connectors: "Коннекторы DRM", tv_standards: "Стандарт DRM", selected: "При следующей загрузке", previous: "Предыдущий профиль", kernel_ready: "Ядро с CVBS"},
    usb0: {udc: "Контроллер", state: "Соединение", current_speed: "Скорость", managed: "Активные функции", saved: "Сохранено", serial: "Последовательный порт", network: "Сетевой интерфейс"}
};
async function update(section, action) {
    const id = section.id;
    const select = section.querySelector("select");
    const buttons = Array.from(section.querySelectorAll("button"));
    const feedback = section.querySelector("p");
    buttons.forEach(button => button.disabled = true);
    const url = "/api/interfaces/" + id;
    async function api(options) {
        const response = await fetch(url, options);
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || response.statusText);
        return data;
    }
    try {
        if (action) {
            const body = action === "undo" ? {action} : {profile: select.value};
            await api({method: "POST", headers: {"Content-Type": "application/json", "X-OPi-Panel": "1"}, body: JSON.stringify(body)});
        }
        const data = await api();
        const list = section.querySelector("dl");
        list.replaceChildren();
        for (const [key, label] of Object.entries(labels[id])) {
            if (!(key in data)) continue;
            const term = document.createElement("dt"), value = document.createElement("dd");
            term.textContent = label;
            const raw = data[key];
            value.textContent = Array.isArray(raw) ? raw.join(", ") || "Отсутствуют" :
                key === "tv_standards" ? Object.entries(raw).map(([name, mode]) => name + " · " + (mode || "неизвестно")).join(", ") || "—" :
                typeof raw === "boolean" ? (raw ? "Есть" : "Отсутствует") : raw || "—";
            list.append(term, value);
        }
        if (select) {
            select.value = data.selected || data.saved;
            for (const option of select.options)
                option.disabled = id === "cvbs" ? option.value !== "hdmi" && !data.kernel_ready :
                    option.value !== "off" && !data.udc;
            if (id === "usb0" && !data.udc) select.value = "off";
            for (const button of buttons)
                button.disabled = button.dataset.action === "undo" ? !data.previous : id === "usb0" && !data.udc && data.saved === "off";
        }
        feedback.textContent = action ? (id === "cvbs" ? "Профиль сохранён для следующей загрузки." : "Профиль применён.") : "";
    } catch (error) { feedback.textContent = error.message; }
}
function refresh() {
    for (const id of Object.keys(labels)) update(document.getElementById(id));
}
for (const button of document.querySelectorAll("[data-action]"))
    button.addEventListener("click", () => update(button.closest("section"), button.dataset.action));
document.getElementById("refresh").addEventListener("click", refresh);
refresh();
