# Arquitectura

## Visión general
```mermaid
flowchart LR
  U[Usuario<br/>cliente · farmacéutico · gerente] --> R[Robotín<br/>Streamlit + LangGraph]
  R -- "JWT firmado en cada solicitud<br/>Streamable HTTP" --> M[Medicina :8001<br/>Python + Prolog]
  R --> S[Soporte :8002<br/>Go + RAG]
  R --> K[Marketing :8003<br/>TypeScript]
  R --> B[Base de datos :8004<br/>Go]
  R --> C[Citas :8005<br/>Python]
  M -- "MCP consultar (token de servicio)" --> B
  K -- "MCP consultar" --> B
  S --> O[(Ollama<br/>embeddings)]
  R --> L[(LLM<br/>Ollama / Groq / Gemini)]
  B --> F[(PostgreSQL farmacia<br/>robotin_cliente · farmaceutico · gerente)]
  C --> D[(PostgreSQL citas<br/>seguridad por filas)]
  C --> G[(Google Calendar<br/>un calendario por sucursal)]
```

## Las tres capas de permisos
```mermaid
flowchart TB
  A["Capa 1 · Robotín<br/>roles.yaml: qué tarjetas y herramientas recibe el modelo"] -->
  B["Capa 2 · Servidor MCP<br/>valida JWT (401/403); rol, cliente y sucursal salen del token"] -->
  C["Capa 3 · PostgreSQL<br/>GRANT SELECT por vistas · seguridad por filas (RLS)"]
```
Aunque el modelo fuera engañado por una inyección de instrucciones, la capa 2 ignora los argumentos de identidad y la capa 3
no devuelve filas ajenas.

## Agendar una cita
```mermaid
sequenceDiagram
  participant U as Cliente
  participant R as Robotín
  participant C as Citas
  participant P as PostgreSQL
  participant G as Google Calendar
  U->>R: "Agéndame una vacuna el lunes a las 9"
  R->>C: consultar_disponibilidad (token del cliente)
  C->>P: ocupados() + horario_atencion
  C->>G: freebusy
  C-->>R: espacios libres
  R->>U: pide confirmación
  U->>R: Sí
  R->>C: agendar_cita
  C->>P: BEGIN · INSERT cita (EXCLUDE gist impide doble reserva)
  C->>G: crear evento (propiedad privada cita_id)
  alt Google falla
    C->>P: ROLLBACK (no queda cita a medias)
  else todo bien
    C->>P: guardar google_event_id · COMMIT
    C-->>R: número de cita
  end
```

## Medicina: dónde vive la lógica
`conocimiento.pl` (Proyecto 1) + `interfaz.pl` hacen todo el razonamiento clínico: puntaje, nivel, contraindicaciones, alergias,
interacciones, signos de alarma. Python solo valida rangos, arma el objetivo de Prolog y lee un JSON. Motor: janus si está
instalado; si no, `swipl` como subproceso.

## Decisiones de diseño
- **Token ≠ secreto**: `JWT_SECRET` nunca sale del servidor; el token dura 5 minutos y se firma por solicitud.
- **Servidores sin estado** (Streamable HTTP sin sesión): cada solicitud trae su token.
- **Citas por rol**: el servidor ofrece una aplicación MCP distinta por rol; la herramienta del cliente no tiene `cliente_id`.
- **Sin datos inventados**: Soporte responde precios solo por coincidencia exacta; Medicina no inventa dosis.
