:- encoding(utf8).
% ============================================================================
% Interfaz entre el servidor MCP (Python) y la base de conocimiento.
% El servidor solo arma un objetivo de Prolog y lee un JSON; toda la lógica
% de diagnóstico, contraindicaciones y signos de alarma está en conocimiento.pl
% y en este archivo (nunca en Python).
% ============================================================================

% ---------------------------------------------------------------- JSON ------
:- consult(conocimiento).

% obj([k-v,...]) -> objeto, lista -> arreglo, b(true|false), nulo.
robotin_json(Goal, Out, Json) :-
    call(Goal),
    with_output_to(string(Json), json_w(Out)).

json_w(obj(Ps)) :- !, write('{'), json_pares(Ps), write('}').
json_w(b(true)) :- !, write(true).
json_w(b(false)) :- !, write(false).
json_w(nulo) :- !, write(null).
json_w(L) :- is_list(L), !, write('['), json_items(L), write(']').
json_w(N) :- number(N), !, write(N).
json_w(A) :- (atom(A) ; string(A)), !, json_str(A).
json_w(T) :- term_to_atom(T, A), json_str(A).

json_pares([]).
json_pares([K-V]) :- !, json_str(K), write(':'), json_w(V).
json_pares([K-V|T]) :- json_str(K), write(':'), json_w(V), write(','), json_pares(T).

json_items([]).
json_items([X]) :- !, json_w(X).
json_items([X|T]) :- json_w(X), write(','), json_items(T).

json_str(A) :-
    ( string(A) -> string_codes(A, Cs) ; atom_codes(A, Cs) ),
    write('"'), forall(member(C, Cs), json_car(C)), write('"').
json_car(0'") :- !, write('\\"').
json_car(0'\\) :- !, write('\\\\').
json_car(10) :- !, write('\\n').
json_car(13) :- !, write('\\r').
json_car(9) :- !, write('\\t').
json_car(C) :- C < 32, !, format('\\u~`0t~16r~4|', [C]).
json_car(C) :- char_code(Ch, C), write(Ch).

% ------------------------------------------------------ normalización ------
canonico(T, C) :- sinonimo_termino(T, C0), !, C = C0.
canonico(T, T).

canon_med(T, C) :- sinonimo_med(T, C0), !, C = C0.
canon_med(T, C) :- medicamento(_, T, _, _), medicamento(C, T, _, _), !.
canon_med(T, T).

canon_alergia(T, C) :- sinonimo_alergia(T, C0), !, C = C0.
canon_alergia(T, T).

med_conocido(M) :- medicamento(M, _, _, _).

% Diagnóstico escrito por el usuario -> enfermedad de la base.
sinonimo_enfermedad(gripe, influenza).
sinonimo_enfermedad(gripa, influenza).
sinonimo_enfermedad(covid, covid_19).
sinonimo_enfermedad(coronavirus, covid_19).
sinonimo_enfermedad(resfriado, resfriado_comun).
sinonimo_enfermedad(catarro, resfriado_comun).
sinonimo_enfermedad(faringitis, faringitis_bacteriana).
sinonimo_enfermedad(gastroenteritis, gastroenteritis_viral).
sinonimo_enfermedad(intoxicacion, intoxicacion_alimentaria).
sinonimo_enfermedad(rinitis, rinitis_alergica).
sinonimo_enfermedad(alergia, rinitis_alergica).
sinonimo_enfermedad(alergia_estacional, rinitis_alergica).

robotin_resolver_enf(T, E) :-
    ( sinonimo_enfermedad(T, E0) -> E = E0 ; E = T ),
    enfermedad_conocida(E), !.

% Tipo de un término del usuario: sintoma, signo, alarma, riesgo, desconocido.
robotin_clasificar(T0, C, Tipo) :-
    canonico(T0, C),
    (   signo_alarma(C) -> Tipo = alarma
    ;   sintoma_caracteristico(_, C) -> Tipo = sintoma
    ;   signo_caracteristico(_, C) -> Tipo = signo
    ;   criterio_riesgo(_, C) -> Tipo = riesgo
    ;   Tipo = desconocido
    ), !.

% ------------------------------------------------------------ casos --------
% Terminos: lista de atomos ya sin acentos. Devuelve en Out los términos
% reconocidos y los no reconocidos.
robotin_crear_caso(Id, Edad, Peso, Emb, Terminos, Alergias, Meds, Out) :-
    atom_concat(p_, Id, Pac),
    assertz(paciente(Id, Pac, Edad, Peso, Emb)),
    assertz(enfermedad_cronica(Pac, ninguna)),
    forall(enfermedad_conocida(E), assertz(enfermedad_candidata(Id, E))),
    findall(C-Tipo, (member(T, Terminos), robotin_clasificar(T, C, Tipo)), Cls),
    forall(member(C-Tipo, Cls), asertar_evidencia(Id, C, Tipo)),
    findall(T, (member(T, Terminos), robotin_clasificar(T, _, desconocido)), Desc),
    (   Alergias == [] -> assertz(alergia(Pac, ninguna))
    ;   forall(member(A, Alergias),
               ( canon_alergia(A, CA), assertz(alergia(Pac, CA)),
                 ( CA \== A -> assertz(alergia(Pac, A)) ; true ) ))
    ),
    (   Meds == [] -> assertz(medicamento_actual(Pac, ninguno))
    ;   forall(member(M, Meds), asertar_med_actual(Pac, M))
    ),
    findall(C, (member(C-Tp, Cls), Tp \== desconocido), Reconocidos),
    Out = obj([reconocidos-Reconocidos, no_reconocidos-Desc]).

asertar_evidencia(Id, C, sintoma) :- assertz(evidencia(Id, sintoma, C)).
asertar_evidencia(Id, C, signo)   :- assertz(evidencia(Id, signo, C)).
asertar_evidencia(Id, C, alarma)  :- assertz(evidencia(Id, signo, C)).
asertar_evidencia(Id, C, riesgo)  :- assertz(antecedente(Id, factor, C)).
asertar_evidencia(_, _, desconocido).

asertar_med_actual(Pac, M) :-
    (   clase_sedante(M) -> assertz(medicamento_actual(Pac, medicamento_sedante))
    ;   canon_med(M, C), assertz(medicamento_actual(Pac, C))
    ).

robotin_borrar_caso(Id) :-
    atom_concat(p_, Id, Pac),
    retractall(paciente(Id, _, _, _, _)),
    retractall(enfermedad_candidata(Id, _)),
    retractall(evidencia(Id, _, _)),
    retractall(antecedente(Id, factor, _)),
    retractall(sospecha_clinica(Id, _)),
    retractall(enfermedad_cronica(Pac, _)),
    retractall(alergia(Pac, _)),
    retractall(medicamento_actual(Pac, _)).

% ------------------------------------------------------ signos de alarma ---
alarmas_caso(Id, Alarmas) :-
    findall(obj([signo-S, destino-D]),
            ( hay_signo_alarma(Id, S), destino_alarma(S, D) ), L0),
    sort(L0, Alarmas).

destino_caso(Id, Destino, Motivos) :-
    alarmas_caso(Id, Alarmas),
    findall(M, requiere_referencia_medica(Id, M), Ms0), sort(Ms0, Motivos),
    (   member(obj([_-_, destino-emergencias]), Alarmas) -> Destino = emergencias
    ;   ( Alarmas \== [] ; Motivos \== [] ) -> Destino = medico
    ;   Destino = ninguno
    ).

referir_obj(Id, obj([destino-D, motivos-Ms, signos_alarma-Alarmas])) :-
    destino_caso(Id, D, Ms), alarmas_caso(Id, Alarmas).

% --------------------------------------------------------- diagnosticar ----
robotin_diagnosticar(Id, Out) :-
    findall(P-E, ( enfermedad_candidata(Id, E),
                   puntaje_diagnostico(Id, E, P), P > 0 ), Ps0),
    sort(0, @>=, Ps0, Ps),
    findall(Fila, ( member(P-E, Ps), fila_dx(Id, E, P, Fila) ), Filas),
    referir_obj(Id, Ref),
    Out = obj([diagnosticos-Filas, referir-Ref]).

fila_dx(Id, E, P, obj([enfermedad-E, puntaje-P, nivel-Nivel,
                      cumple_criterio_minimo-Min,
                      sintomas_coincidentes-Ss, signos_coincidentes-Gs,
                      factores_riesgo_coincidentes-Rs,
                      criterios_exclusion-Ex, justificacion-J])) :-
    nivel_probabilidad(Id, E, Nivel),
    ( cumple_criterio_minimo(Id, E) -> Min = b(true) ; Min = b(false) ),
    findall(S, (sintoma_caracteristico(E, S), hay_sintoma(Id, S)), Ss0), sort(Ss0, Ss),
    findall(S, (signo_caracteristico(E, S), hay_signo(Id, S)), Gs0), sort(Gs0, Gs),
    findall(R, (criterio_riesgo(E, R), antecedente(Id, _, R)), Rs0), sort(Rs0, Rs),
    findall(X, criterio_exclusion(E, X), Ex0), sort(Ex0, Ex),
    length(Ss, NS), length(Gs, NG), length(Rs, NR),
    ( Min == b(true) -> MinTxt = sí ; MinTxt = no ),
    with_output_to(string(J),
        format('Coincide con ~d síntoma(s) ~w, ~d signo(s) ~w y ~d factor(es) de riesgo ~w: puntaje ~d (síntoma +2, signo +2, riesgo +1; nivel alto ≥ 9, medio ≥ 4). Criterio mínimo (2 síntomas o una prueba específica): ~w.',
               [NS, Ss, NG, Gs, NR, Rs, P, MinTxt])).

% --------------------------------------------------------- recomendar ------
robotin_recomendar(Id, Enf, Out) :-
    assertz(sospecha_clinica(Id, Enf)),
    referir_obj(Id, Ref),
    Ref = obj([destino-Destino|_]),
    (   Destino \== ninguno
    ->  Out = obj([recomendar-b(false), referir-Ref, seguros-[], descartados-[],
                   mensaje-'Hay signo de alarma: no se recomienda ningún medicamento; referir antes de cualquier tratamiento.'])
    ;   findall(M, medicamento_seguro(Id, Enf, M), L0), sort(L0, Ms),
        findall(Fila, (member(M, Ms), fila_med(Id, M, Fila)), Seguros),
        % Se revisan los indicados y los de su misma familia (p. ej. los AINE junto al paracetamol).
        findall(M, ( indicado_para(M0, Enf), medicamento(M0, _, _, G0), familia(G0, F),
                     medicamento(M, _, _, G), familia(G, F) ), I0), sort(I0, Ind),
        findall(Fila, ( member(M, Ind), \+ memberchk(M, Ms),
                        once(medicamento_no_seguro(Id, M, R)),
                        fila_descartado(M, R, Fila) ), Descartados),
        (   Seguros == []
        ->  Msg = 'Ningún medicamento de la base es seguro para este paciente y diagnóstico: referir a un profesional.'
        ;   Msg = 'Medicamentos seguros según la base de conocimiento. Dosis solo si existe en el catálogo.'
        ),
        Out = obj([recomendar-b(true), diagnostico-Enf, referir-Ref,
                   seguros-Seguros, descartados-Descartados, mensaje-Msg])
    ).

fila_med(Id, M, obj([medicamento-M, principio_activo-P, grupo-G,
                    requiere_receta-Rec, dosis_referencia-Dosis])) :-
    medicamento(M, P, _, G),
    ( requiere_receta(M) -> Rec = b(true) ; Rec = b(false) ),
    dosis_para(Id, M, Dosis).

% Dosis solo para adultos no embarazadas y solo si existe en el catálogo.
dosis_para(Id, M, Dosis) :-
    paciente(Id, _, Edad, _, Emb),
    (   Edad >= 18, Emb == no, dosis_referencia(M, D) -> Dosis = D
    ;   Edad < 18 -> Dosis = 'No disponible: en menores la dosis depende del peso y requiere valoración profesional.'
    ;   Emb == si -> Dosis = 'No disponible: en embarazo requiere valoración profesional.'
    ;   Dosis = 'No disponible en el catálogo: requiere indicación de un profesional.'
    ).

fila_descartado(M, R, obj([medicamento-M, tipo-Tipo, motivo-Texto])) :-
    motivo(R, Tipo, Texto).

motivo(alergia(A), alergia, T) :- !,
    format(atom(T), 'El paciente tiene alergia a ~w.', [A]).
motivo(condicion(menor_de_edad), edad, 'No recomendado en menores de edad.') :- !.
motivo(condicion(C), contraindicacion, T) :- !,
    format(atom(T), 'Contraindicado por la condición del paciente: ~w.', [C]).
motivo(condicion_del_caso(C), contraindicacion, T) :- !,
    format(atom(T), 'Contraindicado en este caso: ~w.', [C]).
motivo(interaccion(Actual, Desc), interaccion, T) :- !,
    ( explicacion_interaccion(Desc, E) -> true ; E = Desc ),
    format(atom(T), 'Interacción con ~w (medicamento actual): ~w', [Actual, E]).
motivo(R, otro, T) :- format(atom(T), '~w', [R]).

% ------------------------------------------------------- interacciones -----
robotin_interacciones(Meds, Out) :-
    findall(Orig-C, ( member(Orig, Meds),
                      ( clase_sedante(Orig) -> C = medicamento_sedante
                      ; canon_med(Orig, C) ) ), Pares0),
    findall(O, ( member(O-C, Pares0), \+ med_conocido(C), C \== medicamento_sedante ), Desc),
    findall(obj([medicamentos-[O1, O2], gravedad-G, explicacion-E]),
            ( nth1(I, Pares0, O1-C1), nth1(J, Pares0, O2-C2), I < J,
              ( interaccion(C1, C2, D) ; interaccion(C2, C1, D) ),
              ( gravedad_interaccion(D, G) -> true ; G = moderada ),
              ( explicacion_interaccion(D, E) -> true ; E = D ) ),
            L0),
    sort(L0, Interacciones),
    Out = obj([interacciones-Interacciones, sin_datos-Desc]).

% ------------------------------------------------------- alternativas ------
% Una alternativa terapéutica debe ser de la misma familia de medicamentos.
familia(analgesico, analgesico_antipiretico).
familia(aine, analgesico_antipiretico).
familia(G, G).

robotin_alternativas(Id, Med0, Out) :-
    canon_med(Med0, Med),
    referir_obj(Id, Ref), Ref = obj([destino-Destino|_]),
    (   medicamento_no_seguro(Id, Med, R) -> motivo(R, _, Mot), Seguro = b(false)
    ;   Mot = '', Seguro = b(true) ),
    (   Destino \== ninguno -> Alts = []
    ;   medicamento(Med, _, _, GMed), familia(GMed, Fam),
        findall(A-E, ( indicado_para(Med, E), indicado_para(A, E), A \== Med,
                        medicamento(A, _, _, GA), familia(GA, Fam),
                        \+ medicamento_no_seguro(Id, A, _) ), Pares),
        findall(A, member(A-_, Pares), As0), sort(As0, As),
        findall(Fila, ( member(A, As), fila_med(Id, A, F0),
                        F0 = obj(Ps),
                        findall(E, member(A-E, Pares), Es0), sort(Es0, Es),
                        Fila = obj([para-Es|Ps]) ), Alts)
    ),
    Out = obj([medicamento-Med, seguro_para_paciente-Seguro, motivo-Mot,
               referir-Ref, alternativas_terapeuticas-Alts]).

% ------------------------------------------------------------ fichas -------
robotin_resolver_med(T, Id) :- canon_med(T, Id), med_conocido(Id).

robotin_ficha(T, Out) :-
    robotin_resolver_med(T, M),
    medicamento(M, P, Ind, G),
    findall(E, indicado_para(M, E), Es0), sort(Es0, Es),
    findall(C, contraindicacion(M, C), Cs0), sort(Cs0, Cs),
    findall(obj([con-O, gravedad-Gr, explicacion-Ex]),
            ( ( interaccion(M, O, D) ; interaccion(O, M, D) ),
              ( gravedad_interaccion(D, Gr) -> true ; Gr = moderada ),
              ( explicacion_interaccion(D, Ex) -> true ; Ex = D ) ), Is0),
    sort(Is0, Is),
    ( requiere_receta(M) -> Rec = b(true) ; Rec = b(false) ),
    ( dosis_referencia(M, Dosis) -> true
    ; Dosis = 'No disponible en el catálogo: requiere indicación de un profesional.' ),
    Out = obj([medicamento-M, principio_activo-P, grupo-G, indicacion-Ind,
               enfermedades_indicadas-Es, contraindicaciones-Cs, interacciones-Is,
               dosis_referencia-Dosis, requiere_receta-Rec]).

robotin_enfermedades(Out) :-
    findall(obj([enfermedad-E, sintomas-Ss, signos-Gs, pruebas-Pr,
                 factores_riesgo-Rs, criterios_exclusion-Ex,
                 criterio_minimo-'Al menos dos síntomas característicos o una prueba positiva específica',
                 medicamentos_indicados-Ms]),
            ( enfermedad_conocida(E),
              findall(S, sintoma_caracteristico(E, S), Ss),
              findall(S, signo_caracteristico(E, S), Gs),
              findall(obj([prueba-P, resultado-R]), prueba_caracteristica(E, P, R), Pr),
              findall(R, criterio_riesgo(E, R), Rs),
              findall(X, criterio_exclusion(E, X), Ex),
              findall(M, indicado_para(M, E), Ms0), sort(Ms0, Ms) ), Out).

robotin_signos_alarma(Out) :-
    findall(obj([signo-S, destino-D, indicacion-T]),
            ( signo_alarma(S), destino_alarma(S, D),
              ( D == emergencias -> T = 'Referir a emergencias de inmediato'
              ; T = 'Referir a un médico antes de cualquier tratamiento' ) ), Out).

robotin_vocabulario(Out) :-
    findall(S, sintoma_caracteristico(_, S), A), sort(A, Sin),
    findall(S, signo_caracteristico(_, S), B), sort(B, Sig),
    findall(S, signo_alarma(S), Al0), sort(Al0, Al),
    findall(S, criterio_riesgo(_, S), R0), sort(R0, Ri),
    findall(E, enfermedad_conocida(E), En),
    findall(M, med_conocido(M), Me),
    Out = obj([sintomas-Sin, signos-Sig, signos_alarma-Al, factores_riesgo-Ri,
               enfermedades-En, medicamentos-Me]).

% --------------------------------------------------- punto de entrada ------
% Modo línea de comandos: lee un término  Objetivo-Salida  por la entrada
% estándar y escribe un JSON. Cada petición es un proceso nuevo (sin estado).
robotin_ejecutar(Goal-Out, Json) :-
    (   catch(robotin_json(Goal, Out, Json), E,
              ( with_output_to(string(Json), json_w(obj([error-E]))) ))
    ->  true
    ;   Json = "{\"error\":\"sin_solucion\"}"
    ).

% Modo janus: recibe el texto del objetivo y devuelve solo el JSON (cadena).
robotin_janus(Texto, Json) :-
    term_string(Q, Texto),
    robotin_ejecutar(Q, Json).

robotin_main :-
    set_stream(user_input, encoding(utf8)),
    set_stream(user_output, encoding(utf8)),
    read_term(user_input, Q, []),
    robotin_ejecutar(Q, Json),
    write(Json), nl.
