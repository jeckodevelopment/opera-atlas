(() => {
  const list = document.getElementById("composer-credit-list");
  if (!list) return;
  const link = (url, label) => {
    const a = document.createElement("a");
    const parsed = new URL(url);
    if (parsed.protocol !== "https:") throw new Error("Invalid credit URL");
    a.href = parsed.href;
    a.textContent = label;
    return a;
  };
  const biographyList = document.getElementById("composer-biography-source-list");
  if (biographyList) {
    Promise.all([
      fetch(new URL("composer-profiles.json", document.baseURI)).then(r => { if (!r.ok) throw new Error("Sources unavailable"); return r.json(); }),
      fetch(new URL("integrations/v1/entities.json", document.baseURI)).then(r => { if (!r.ok) throw new Error("Index unavailable"); return r.json(); })
    ]).then(([registry,index]) => {
      const fragment = document.createDocumentFragment();
      const composers = index.entities.filter(e => e.type === "composer").sort((a,b) => a.title.localeCompare(b.title,"it"));
      for (const composer of composers) {
        const sources = registry.profiles?.[composer.id]?.sources || [];
        const links = [];
        for (const source of sources) {
          try { if (source.label && source.url) links.push(link(source.url,source.label)); } catch {}
        }
        if (!links.length) continue;
        const li = document.createElement("li");
        li.append(composer.title + ": ");
        links.forEach((a,i) => { if (i) li.append(" · "); li.append(a); });
        fragment.append(li);
      }
      biographyList.replaceChildren(fragment);
      if (!biographyList.childElementCount) biographyList.textContent = "Fonti non disponibili.";
    }).catch(() => { biographyList.textContent = "Fonti temporaneamente non disponibili."; });
  }
  Promise.all([
    fetch(new URL("integrations/v1/entities.json", document.baseURI))
      .then(response => { if (!response.ok) throw new Error("Index unavailable"); return response.json(); }),
    fetch(new URL("composer-local-media.json", document.baseURI))
      .then(response => response.ok ? response.json() : {}).catch(() => ({}))
  ]).then(([index,local]) => {
      for (const e of index.entities.filter(e => e.type === "composer")) {
        const document = local.portraits?.[e.id];
        if (document?.usage === "site_only_production_document" && document.media_kind === "archival_document") {
          e.editorial_image = document;
        }
      }
      const entries = index.entities.filter(e => e.type === "composer" && (e.image || e.editorial_image || e.source_reference))
        .sort((a,b) => a.title.localeCompare(b.title, "it"));
      const fragment = document.createDocumentFragment();
      for (const e of entries) {
        for (const photo of [e.image, e.editorial_image].filter(Boolean)) {
          const li = document.createElement("li");
          li.append(e.title + ": " + photo.credit + " — ",
            link(photo.source_url, "Fonte"), " · ", link(photo.license_url, "Diritti"));
          fragment.append(li);
        }
      }
      const references = entries.filter(e => e.source_reference && !e.image && !e.editorial_image);
      for (const e of references) {
        const ref = e.source_reference;
        const li = document.createElement("li");
        li.append(e.title + ": ", link(ref.source_url, ref.source));
        if (ref.image_url) li.append(" — ", link(ref.image_url, "Ritratto presso la fonte"), " — " + ref.author);
        li.append(" (fonte esterna; riutilizzo non verificato)");
        fragment.append(li);
      }
      list.replaceChildren(fragment);
      if (!entries.length) list.textContent = "Nessun ritratto disponibile.";
    })
    .catch(() => { list.textContent = "Crediti temporaneamente non disponibili."; });
})();
