// Halaman "Tanya PolaKu": tanya-jawab bebas tentang pola bilangan (AI, opsional).
import { h, kepala } from "../ui.js";
import { panelTanya, statusAI } from "../ai.js";

export async function halamanTanya() {
  const aktif = await statusAI();
  return h("div", { class: "halaman" },
    kepala("Tanya PolaKu", "#/", "", "🤖"),
    aktif
      ? [
        h("p", { class: "pengantar" }, "Tanyakan apa saja tentang pola bilangan. PolaKu akan menjelaskan dengan contoh, bukan mengerjakan soalmu."),
        h("div", { class: "kartu" }, panelTanya({ mode: "chat" })),
      ]
      : h("div", { class: "kartu kartu-info" },
        h("p", {}, "Fitur Tanya PolaKu sedang tidak tersedia."),
        h("p", { class: "kecil" }, "Fitur ini butuh internet dan harus diaktifkan oleh guru/peneliti di server. Kamu tetap bisa belajar memakai petunjuk di setiap soal.")));
}
