// Gestión del listín desde /listin: alta, edición, borrado y carga desde Excel.
// Diseño: docs/superpowers/specs/2026-12-17-gestion-listin-design.md
//
// Todo el texto que viene de la base de datos se inserta con textContent.
(() => {
    "use strict";

    const CAMPOS = ["nombre", "apellidos", "tipo_personal", "sede", "despacho",
        "departamento", "cargo", "extension", "telefono"];
    const ETIQUETAS = {
        nombre: "Nombre", apellidos: "Apellidos", tipo_personal: "Tipo", sede: "Sede",
        despacho: "Despacho", departamento: "Departamento", cargo: "Cargo",
        extension: "Extensión", telefono: "Teléfono",
    };
    const CLAVE_MENSAJE = "mensaje_listin";

    const $ = (id) => document.getElementById(id);

    // ------------------------------------------------------------------
    // Utilidades
    // ------------------------------------------------------------------

    /** Crea un elemento. Los hijos de tipo texto se añaden como texto, nunca como HTML. */
    function el(tag, atributos = {}, hijos = []) {
        const nodo = document.createElement(tag);
        for (const [clave, valor] of Object.entries(atributos)) {
            if (clave === "class") nodo.className = valor;
            else if (clave.startsWith("on")) nodo.addEventListener(clave.slice(2), valor);
            else if (valor === true) nodo.setAttribute(clave, "");
            else if (valor !== false && valor != null) nodo.setAttribute(clave, valor);
        }
        for (const hijo of [].concat(hijos)) {
            if (hijo == null) continue;
            nodo.append(hijo instanceof Node ? hijo : document.createTextNode(String(hijo)));
        }
        return nodo;
    }

    function textoError(datos, porDefecto = "Ha ocurrido un error. Inténtalo de nuevo.") {
        const detalle = datos && datos.detail;
        if (typeof detalle === "string") return detalle;
        if (Array.isArray(detalle)) {
            const campos = detalle
                .map((e) => ETIQUETAS[e.loc && e.loc[e.loc.length - 1]])
                .filter(Boolean);
            return campos.length
                ? "Revisa estos campos: " + [...new Set(campos)].join(", ")
                : "Revisa los datos introducidos.";
        }
        return porDefecto;
    }

    function mostrarError(texto) {
        const caja = $("msg-gestion");
        caja.textContent = texto;
        caja.className = "admin-error";
        caja.hidden = false;
        caja.scrollIntoView({ block: "nearest" });
    }

    function mostrarInfo(texto) {
        const caja = $("msg-gestion");
        caja.textContent = texto;
        caja.className = "admin-info";
        caja.hidden = false;
    }

    function limpiarMensaje() {
        $("msg-gestion").hidden = true;
    }

    /** Guarda el mensaje de éxito y recarga /listin conservando los filtros de la URL. */
    function exito(texto) {
        sessionStorage.setItem(CLAVE_MENSAJE, texto);
        location.reload();
    }

    /** Muestra un aviso sobre el listín (fuera de la ventana de gestión). */
    function mostrarMensajePagina(texto, clase) {
        const caja = $("mensaje");
        caja.textContent = texto;
        caja.className = clase;
        caja.hidden = false;
        setTimeout(() => { caja.hidden = true; }, 8000);
    }

    function mostrarMensajeGuardado() {
        const texto = sessionStorage.getItem(CLAVE_MENSAJE);
        if (!texto) return;
        sessionStorage.removeItem(CLAVE_MENSAJE);
        mostrarMensajePagina(texto, "ok");
    }

    // ------------------------------------------------------------------
    // Llamadas al servidor. Ante un 401 pide la contraseña y repite la
    // petición, para no perder lo que se estaba haciendo.
    // ------------------------------------------------------------------

    async function pedir(url, opciones) {
        const respuesta = await fetch(url, opciones);
        if (respuesta.status !== 401) return respuesta;
        await pedirLogin();
        return fetch(url, opciones);
    }

    async function api(metodo, url, cuerpo) {
        const opciones = { method: metodo, credentials: "same-origin", headers: {} };
        if (cuerpo instanceof FormData) {
            opciones.body = cuerpo;
        } else if (cuerpo !== undefined) {
            opciones.headers["Content-Type"] = "application/json";
            opciones.body = JSON.stringify(cuerpo);
        }
        const respuesta = await pedir(url, opciones);
        let datos = null;
        try { datos = await respuesta.json(); } catch (_) { /* respuesta sin JSON */ }
        return { ok: respuesta.ok, status: respuesta.status, datos };
    }

    // ------------------------------------------------------------------
    // Login
    // ------------------------------------------------------------------

    let loginPendiente = null; // { resolver, rechazar }

    function pedirLogin() {
        if (loginPendiente) return loginPendiente.promesa;
        let resolver, rechazar;
        const promesa = new Promise((res, rej) => { resolver = res; rechazar = rej; });
        loginPendiente = { promesa, resolver, rechazar };
        $("login-error").hidden = true;
        $("login-password").value = "";
        $("dlg-login").showModal();
        $("login-password").focus();
        return promesa;
    }

    function terminarLogin(ok) {
        if (!loginPendiente) return;
        const pendiente = loginPendiente;
        loginPendiente = null;
        if ($("dlg-login").open) $("dlg-login").close();
        if (ok) pendiente.resolver();
        else pendiente.rechazar(new Error("login cancelado"));
    }

    $("form-login").addEventListener("submit", async (evento) => {
        evento.preventDefault();
        const respuesta = await fetch("/api/admin/login", {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ password: $("login-password").value }),
        });
        if (respuesta.ok) {
            terminarLogin(true);
        } else {
            let datos = null;
            try { datos = await respuesta.json(); } catch (_) { /* nada */ }
            $("login-error").textContent = textoError(datos, "Contraseña incorrecta");
            $("login-error").hidden = false;
            $("login-password").select();
        }
    });
    $("login-cancelar").addEventListener("click", () => terminarLogin(false));
    $("dlg-login").addEventListener("close", () => terminarLogin(false));

    // ------------------------------------------------------------------
    // Ventana de gestión y pestañas
    // ------------------------------------------------------------------

    let modo = "alta";        // "alta" | "edicion"
    let idEdicion = null;
    let pestanaActual = "nuevo";

    function abrirGestion() {
        cambiarPestana("nuevo");
        $("dlg-gestion").showModal();
    }

    function cambiarPestana(pestana) {
        pestanaActual = pestana;
        clearTimeout(temporizadorBusqueda);
        limpiarMensaje();
        document.querySelectorAll(".admin-pestanas [data-pestana]").forEach((boton) => {
            const activa = boton.dataset.pestana === pestana;
            boton.classList.toggle("activa", activa);
            boton.setAttribute("aria-selected", activa ? "true" : "false");
        });
        $("panel-contacto").hidden = pestana === "excel";
        $("panel-excel").hidden = pestana !== "excel";
        $("zona-busqueda").hidden = pestana !== "editar" && pestana !== "eliminar";
        if (pestana === "nuevo") {
            prepararAlta();
        } else if (pestana === "editar" || pestana === "eliminar") {
            $("form-contacto").hidden = true;
            $("buscar-edicion").value = "";
            $("resultados-edicion").replaceChildren();
            $("buscar-edicion").focus();
        }
    }

    function prepararAlta() {
        modo = "alta";
        idEdicion = null;
        prepararSelectorTipo("");
        $("form-contacto").reset();
        $("form-contacto").hidden = false;
        $("titulo-formulario").textContent = "Nuevo contacto";
        $("btn-cancelar-edicion").hidden = true;
    }

    document.querySelectorAll(".admin-pestanas [data-pestana]").forEach((boton) => {
        boton.addEventListener("click", () => cambiarPestana(boton.dataset.pestana));
    });

    $("btn-actualizar").addEventListener("click", async () => {
        let estado;
        try {
            const respuesta = await fetch("/api/admin/estado", { credentials: "same-origin" });
            if (!respuesta.ok) throw new Error(String(respuesta.status));
            estado = await respuesta.json();
        } catch (_) {
            mostrarMensajePagina("No se pudo conectar con el servidor. Inténtalo de nuevo.", "error");
            return;
        }
        if (!estado.admin) {
            try { await pedirLogin(); } catch (_) { return; }
        }
        abrirGestion();
    });

    $("btn-cerrar-gestion").addEventListener("click", () => $("dlg-gestion").close());

    $("btn-logout").addEventListener("click", async (evento) => {
        evento.preventDefault();
        await fetch("/api/admin/logout", { method: "POST", credentials: "same-origin" });
        $("dlg-gestion").close();
    });

    // ------------------------------------------------------------------
    // Formulario de contacto (alta y edición)
    // ------------------------------------------------------------------

    function leerFormulario() {
        const formulario = $("form-contacto");
        const datos = {};
        for (const campo of CAMPOS) datos[campo] = formulario.elements[campo].value.trim();
        return datos;
    }

    function rellenarFormulario(contacto) {
        const formulario = $("form-contacto");
        for (const campo of CAMPOS) {
            if (campo !== "tipo_personal") formulario.elements[campo].value = contacto[campo] || "";
        }
        prepararSelectorTipo(contacto.tipo_personal);
    }

    /** Los contactos cargados desde Excel pueden tener un tipo distinto de PDI/PAS:
     *  se ofrece como opción para poder editar el resto sin cambiarlo. */
    function prepararSelectorTipo(tipoActual) {
        const selector = $("form-contacto").elements.tipo_personal;
        selector.querySelectorAll("option.tipo-antiguo").forEach((o) => o.remove());
        const tipo = (tipoActual || "").trim();
        const existente = [...selector.options].find((o) => o.value.toLowerCase() === tipo.toLowerCase());
        if (existente) {
            selector.value = existente.value;
        } else if (tipo) {
            selector.append(el("option", { value: tipo, class: "tipo-antiguo" }, tipo));
        }
    }

    function bloquearGuardar(bloquear) {
        $("btn-guardar").disabled = bloquear;
    }

    $("form-contacto").addEventListener("submit", async (evento) => {
        evento.preventDefault();
        limpiarMensaje();
        bloquearGuardar(true);
        try {
            if (modo === "alta") await guardarAlta(leerFormulario());
            else await guardarEdicion(leerFormulario());
        } catch (_) {
            // Login cancelado: el formulario se conserva.
        } finally {
            bloquearGuardar(false);
        }
    });

    async function guardarAlta(datos) {
        const r = await api("POST", "/api/contactos/comprobar", datos);
        if (!r.ok) return mostrarError(textoError(r.datos));
        if (r.datos.mismo_nombre.length === 0) return crearContacto(datos);
        avisoMismoNombre(datos, r.datos);
    }

    async function crearContacto(datos) {
        const r = await api("POST", "/api/contactos", datos);
        if (r.ok) return exito("Contacto añadido correctamente");
        mostrarError(textoError(r.datos));
    }

    /** "Sí" y "Continuar": comprobación completa de todos los campos. */
    async function continuarAlta(datos, comprobacion) {
        cerrarAviso();
        if (comprobacion.repetido) return mostrarError("El contacto está repetido");
        try { await crearContacto(datos); } catch (_) { /* login cancelado: se conserva el formulario */ }
    }

    async function guardarEdicion(datos) {
        const r = await api("POST", `/api/contactos/comprobar?excluir_id=${idEdicion}`, datos);
        if (!r.ok) return mostrarError(textoError(r.datos));
        if (r.datos.repetido) return mostrarError("El contacto está repetido");
        const g = await api("PUT", `/api/contactos/${idEdicion}`, datos);
        if (!g.ok) return mostrarError(textoError(g.datos));
        if (!g.datos.cambiado) return mostrarInfo("No hay cambios que guardar");
        exito("Contacto editado correctamente");
    }

    // ------------------------------------------------------------------
    // Avisos: mismo nombre y "Examinar contacto"
    // ------------------------------------------------------------------

    function abrirAviso(texto, detalle, botones) {
        $("aviso-texto").textContent = texto;
        $("aviso-detalle").replaceChildren(...[].concat(detalle || []));
        $("aviso-botones").replaceChildren(...botones);
        if (!$("dlg-aviso").open) $("dlg-aviso").showModal();
    }

    function cerrarAviso() {
        if ($("dlg-aviso").open) $("dlg-aviso").close();
    }

    function boton(texto, accion, clase) {
        return el("button", { type: "button", class: clase, onclick: accion }, texto);
    }

    function avisoMismoNombre(datos, comprobacion) {
        abrirAviso(
            "Ya existe un contacto con ese nombre y apellidos, ¿Desea continuar?",
            null,
            [
                boton("Sí", () => continuarAlta(datos, comprobacion)),
                boton("Examinar contacto", () => examinarContacto(datos, comprobacion), "reset-button"),
            ],
        );
    }

    function examinarContacto(datos, comprobacion) {
        const filas = comprobacion.mismo_nombre.map((c) => filaContacto(
            comprobacion.mismo_nombre.length > 1 ? `Existente ${c.id}` : "Existente", c));
        filas.push(filaContacto("Nuevo", datos, "admin-fila-nueva"));
        abrirAviso(
            comprobacion.mismo_nombre.length > 1
                ? "Contactos existentes con ese nombre y apellidos:"
                : "Contacto existente con ese nombre y apellidos:",
            tablaContactos(filas),
            [
                boton("Continuar", () => continuarAlta(datos, comprobacion)),
                boton("Descartar", () => { cerrarAviso(); prepararAlta(); }, "reset-button"),
            ],
        );
    }

    function tablaContactos(filas) {
        return el("div", { class: "admin-tabla-scroll" }, el("table", { class: "admin-tabla" }, [
            el("thead", {}, el("tr", {}, [el("th", {}, ""), ...CAMPOS.map((c) => el("th", {}, ETIQUETAS[c]))])),
            el("tbody", {}, filas),
        ]));
    }

    function filaContacto(titulo, contacto, clase, resaltar = []) {
        return el("tr", { class: clase }, [
            el("th", {}, titulo),
            ...CAMPOS.map((c) => el("td", { class: resaltar.includes(c) ? "cambio" : null }, contacto[c] || "")),
        ]);
    }

    // ------------------------------------------------------------------
    // Editar y eliminar: búsqueda y selección
    // ------------------------------------------------------------------

    let temporizadorBusqueda = null;

    $("buscar-edicion").addEventListener("input", () => {
        clearTimeout(temporizadorBusqueda);
        temporizadorBusqueda = setTimeout(buscarContactos, 300);
    });

    async function buscarContactos() {
        const pestana = pestanaActual;
        const q = $("buscar-edicion").value.trim();
        const lista = $("resultados-edicion");
        if (!q) return lista.replaceChildren();
        let r;
        try { r = await api("GET", `/api/contactos/buscar?q=${encodeURIComponent(q)}`); } catch (_) { return; }
        // Respuesta atrasada: ya se busca otra cosa o se ha cambiado de pestaña
        if (pestana !== pestanaActual || q !== $("buscar-edicion").value.trim()) return;
        if (!r.ok) return mostrarError(textoError(r.datos));
        if (r.datos.length === 0) return lista.replaceChildren(el("li", { class: "admin-vacio" }, "Sin resultados"));
        lista.replaceChildren(...r.datos.map((c) => el("li", {}, el("button", {
            type: "button",
            class: "admin-resultado",
            onclick: () => (pestana === "eliminar" ? confirmarEliminar(c) : elegirParaEditar(c)),
        }, [c.nombre, " ", c.apellidos, " · ", c.sede || "sin sede", " · ", c.despacho || "sin despacho"]))));
    }

    function elegirParaEditar(contacto) {
        limpiarMensaje();
        modo = "edicion";
        idEdicion = contacto.id;
        rellenarFormulario(contacto);
        $("titulo-formulario").textContent = `Editando: ${contacto.nombre} ${contacto.apellidos}`;
        $("form-contacto").hidden = false;
        $("btn-cancelar-edicion").hidden = false;
        $("resultados-edicion").replaceChildren();
    }

    $("btn-cancelar-edicion").addEventListener("click", () => cambiarPestana("editar"));

    // ------------------------------------------------------------------
    // Eliminar
    // ------------------------------------------------------------------

    function confirmarEliminar(contacto) {
        limpiarMensaje();
        const cancelar = boton("Cancelar", cerrarAviso, "reset-button");
        const eliminar = boton("Eliminar", () => eliminarContacto(contacto, eliminar), "admin-peligro");
        abrirAviso(
            `¿Eliminar a ${contacto.nombre} ${contacto.apellidos}?`,
            [
                el("p", {}, "Esta acción no se puede deshacer."),
                el("table", { class: "admin-tabla" }, el("tbody", {}, CAMPOS.map((c) => el("tr", {}, [
                    el("th", { scope: "row" }, ETIQUETAS[c]),
                    el("td", {}, contacto[c] || "—"),
                ])))),
            ],
            [cancelar, eliminar],
        );
        cancelar.focus(); // un Intro accidental no debe borrar
    }

    async function eliminarContacto(contacto, botonEliminar) {
        botonEliminar.disabled = true;
        try {
            const r = await api("DELETE", `/api/contactos/${contacto.id}`);
            if (r.ok) return exito("Contacto eliminado correctamente");
            cerrarAviso();
            if (r.status === 404) await buscarContactos();
            mostrarError(textoError(r.datos));
        } catch (error) {
            // Si se cancela el login, la confirmación sigue abierta
            if (error.message !== "login cancelado") {
                cerrarAviso();
                mostrarError("No se pudo conectar con el servidor. Inténtalo de nuevo.");
            }
        } finally {
            botonEliminar.disabled = false;
        }
    }

    // ------------------------------------------------------------------
    // Cargar Excel
    // ------------------------------------------------------------------

    let analisis = null;

    $("btn-descargar-excel").addEventListener("click", async () => {
        limpiarMensaje();
        $("btn-descargar-excel").disabled = true;
        try {
            const respuesta = await pedir("/api/listin/excel/descargar", { credentials: "same-origin" });
            if (!respuesta.ok) return mostrarError("No se pudo descargar el Excel. Inténtalo de nuevo.");
            const nombre = /filename="([^"]+)"/.exec(respuesta.headers.get("Content-Disposition") || "");
            const url = URL.createObjectURL(await respuesta.blob());
            const enlace = el("a", { href: url, download: nombre ? nombre[1] : "listin.xlsx" });
            document.body.append(enlace);
            enlace.click();
            enlace.remove();
            setTimeout(() => URL.revokeObjectURL(url), 60000);
        } catch (error) {
            // Si se cancela el login no hay nada que avisar
            if (error.message !== "login cancelado") {
                mostrarError("No se pudo descargar el Excel. Inténtalo de nuevo.");
            }
        } finally {
            $("btn-descargar-excel").disabled = false;
        }
    });

    $("btn-analizar").addEventListener("click", async () => {
        limpiarMensaje();
        $("resultado-excel").hidden = true;
        const fichero = $("fichero-excel").files[0];
        if (!fichero) return mostrarError("Elige un fichero Excel (.xlsx)");
        const formulario = new FormData();
        formulario.append("fichero", fichero);
        $("btn-analizar").disabled = true;
        try {
            const r = await api("POST", "/api/listin/excel/analizar", formulario);
            if (!r.ok) return mostrarError(textoError(r.datos));
            analisis = r.datos;
            pintarAnalisis();
        } catch (_) {
            // Login cancelado
        } finally {
            $("btn-analizar").disabled = false;
        }
    });

    function pintarAnalisis() {
        const { nuevos, omitidos, conflictos, ignoradas } = analisis;
        $("resumen-excel").textContent =
            `${nuevos.length} nuevos · ${omitidos} ya estaban en el listín · ` +
            `${conflictos.length} con cambios · ${ignoradas.length} filas ignoradas`;
        $("ignoradas-excel").replaceChildren(
            ...ignoradas.map((i) => el("li", {}, `Fila ${i.fila}: ${i.motivo}`)));
        $("zona-nuevos-excel").hidden = nuevos.length === 0;
        $("nuevos-excel").replaceChildren(
            ...nuevos.map((c) => el("li", {}, `${c.nombre} ${c.apellidos} · ${c.sede || "sin sede"}`)));
        $("conflictos-excel").replaceChildren(...conflictos.map(pintarConflicto));
        const hayAlgo = nuevos.length > 0 || conflictos.length > 0;
        $("btn-confirmar-excel").disabled = !hayAlgo;
        if (!hayAlgo) mostrarInfo("No hay nada que cargar");
        $("resultado-excel").hidden = false;
    }

    function pintarConflicto(conflicto, indice) {
        const nombreGrupo = `decision-${indice}`;
        const tbody = el("tbody");
        const varios = conflicto.existentes.length > 1;

        const selector = varios ? el("select", { class: "admin-destino", "data-indice": indice },
            conflicto.existentes.map((c) => el("option", {
                value: c.id, selected: c.id === conflicto.sugerido_id,
            }, `${c.nombre} ${c.apellidos} · ${c.sede || "sin sede"} · ${c.despacho || "sin despacho"}`))) : null;

        const destinoActual = () => (varios ? Number(selector.value) : conflicto.existentes[0].id);

        function repintarFilas() {
            const destino = destinoActual();
            const filas = conflicto.existentes.map((c) => filaContacto(
                varios ? `Actual ${c.id === destino ? "(destino)" : ""}` : "Actual",
                c, c.id === destino ? "admin-fila-destino" : null,
                conflicto.campos_distintos[c.id] || []));
            filas.push(filaContacto("Excel", conflicto.excel, "admin-fila-nueva",
                conflicto.campos_distintos[destino] || []));
            tbody.replaceChildren(...filas);
        }

        const opciones = [
            ["actualizar", "Actualizar"], ["anadir", "Añadir como nuevo"], ["descartar", "Descartar"],
        ].map(([valor, texto]) => el("label", { class: "admin-opcion" }, [
            el("input", { type: "radio", name: nombreGrupo, value: valor, checked: valor === conflicto.accion_sugerida }),
            texto,
        ]));

        if (selector) selector.addEventListener("change", repintarFilas);
        repintarFilas();

        const nota = conflicto.accion_sugerida === "anadir"
            ? el("div", { class: "admin-nota" },
                "Los contactos existentes con este nombre ya coinciden con otras filas del Excel: " +
                "se propone añadirlo como nuevo (homónimo).")
            : null;

        return el("div", { class: "admin-conflicto", "data-indice": indice }, [
            el("h4", {}, `Fila ${conflicto.fila} del Excel`),
            nota,
            el("div", { class: "admin-tabla-scroll" }, el("table", { class: "admin-tabla" }, [
                el("thead", {}, el("tr", {}, [el("th", {}, ""), ...CAMPOS.map((c) => el("th", {}, ETIQUETAS[c]))])),
                tbody,
            ])),
            el("div", { class: "admin-opciones" }, [
                ...opciones,
                selector ? el("label", { class: "admin-opcion" }, ["Contacto a actualizar: ", selector]) : null,
            ]),
        ]);
    }

    $("btn-confirmar-excel").addEventListener("click", async () => {
        if (!analisis) return;
        limpiarMensaje();
        const decisiones = analisis.conflictos.map((conflicto, indice) => {
            const accion = document.querySelector(`input[name="decision-${indice}"]:checked`).value;
            const selector = document.querySelector(`select.admin-destino[data-indice="${indice}"]`);
            const idDestino = selector ? Number(selector.value) : conflicto.existentes[0].id;
            return {
                accion,
                datos: conflicto.excel,
                id_destino: accion === "actualizar" ? idDestino : null,
            };
        });

        // Un contacto existente solo puede actualizarse desde una fila
        const filasPorDestino = new Map();
        decisiones.forEach((d, indice) => {
            if (d.accion !== "actualizar") return;
            const filas = filasPorDestino.get(d.id_destino) || [];
            filas.push(analisis.conflictos[indice].fila);
            filasPorDestino.set(d.id_destino, filas);
        });
        const choque = [...filasPorDestino.values()].find((filas) => filas.length > 1);
        if (choque) {
            return mostrarError(
                `Las filas ${choque.join(", ")} del Excel actualizan el mismo contacto. ` +
                "Elige «Añadir como nuevo» o «Descartar» en todas menos una.");
        }
        if (analisis.nuevos.length === 0 && decisiones.every((d) => d.accion === "descartar")) {
            return mostrarInfo("No hay nada que cargar: has descartado todas las filas");
        }

        $("btn-confirmar-excel").disabled = true;
        try {
            const r = await api("POST", "/api/listin/excel/confirmar", { nuevos: analisis.nuevos, decisiones });
            if (!r.ok) return mostrarError(textoError(r.datos));
            const { cargados: n, omitidos } = r.datos;
            let texto = n === 1 ? "1 contacto cargado correctamente" : `${n} contactos cargados correctamente`;
            if (omitidos > 0) {
                texto += omitidos === 1
                    ? " (1 fila omitida: el listín cambió mientras revisabas y ya estaba o quedaría repetida)"
                    : ` (${omitidos} filas omitidas: el listín cambió mientras revisabas y ya estaban o quedarían repetidas)`;
            }
            exito(texto);
        } catch (_) {
            // Login cancelado
        } finally {
            $("btn-confirmar-excel").disabled = false;
        }
    });

    mostrarMensajeGuardado();
})();
