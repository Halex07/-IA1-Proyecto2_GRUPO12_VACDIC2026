% Robotin - modulo Medicina 

:- encoding(utf8).

% Punto de entrada del modulo Medicina.
% Se usa ensure_loaded para compartir el espacio de predicados (user) entre
% archivos; asi se conserva la compatibilidad con las consultas existentes.
:- ensure_loaded('pacientes.pl').
:- ensure_loaded('enfermedades.pl').
:- ensure_loaded('interacciones.pl').
:- ensure_loaded('diagnostico.pl').
:- ensure_loaded('seguridad.pl').
:- ensure_loaded('recomendaciones.pl').
:- ensure_loaded('explicaciones.pl').

% ----------------------------------------------------------------------------
% 20. BITACORA DE CONSULTA
% ----------------------------------------------------------------------------

registrar_accion(Caso, Usuario, Accion) :-
    get_time(Tiempo),
    assertz(bitacora(Caso, Usuario, registro(Tiempo, Accion))).

ver_bitacora(Caso) :-
    bitacora(Caso, Usuario, Registro),
    format('Usuario: ~w | ~w~n', [Usuario, Registro]),
    fail.
ver_bitacora(_).

% ----------------------------------------------------------------------------
% 21. PISTAS PARA LA INVESTIGACION
% ----------------------------------------------------------------------------

pista(caso_fiebre, 'Investigue la exposicion a mosquitos y revise el recuento de plaquetas antes de considerar analgesicos antiinflamatorios.').
pista(caso_digestivo, 'Pregunte por alimentos consumidos recientemente, conservacion de alimentos y tiempo de evolucion.').
pista(caso_respiratorio, 'Compare la presencia de picazon, estornudos y ojos llorosos con fiebre y hallazgos de imagen.').

consultar_pista(Caso) :-
    pista(Caso, Texto),
    format('PISTA: ~w~n', [Texto]).

% ----------------------------------------------------------------------------
% 22. INFORMES
% ----------------------------------------------------------------------------

imprimir_lista([]) :-
    writeln('  - Ninguno').
imprimir_lista([H|T]) :-
    format('  - ~w~n', [H]),
    imprimir_lista(T).

imprimir_candidatas(Caso) :-
    writeln('Enfermedades candidatas:'),
    lista_candidatas(Caso, Lista),
    imprimir_lista(Lista).

imprimir_evidencias(Caso) :-
    writeln('Evidencias registradas:'),
    forall(evidencia(Caso, Tipo, E),
           format('  - ~w: ~w~n', [Tipo, E])).

imprimir_diagnosticos(Caso) :-
    writeln('Evaluacion de diagnosticos:'),
    forall(
        enfermedad_candidata(Caso, E),
        (
            puntaje_diagnostico(Caso, E, P),
            (diagnostico_descartado(Caso, E, R) ->
                format('  - ~w: DESCARTADO por ~w (puntaje ~w)~n', [E, R, P])
            ;
                nivel_probabilidad(Caso, E, Nivel),
                format('  - ~w: ~w (puntaje ~w)~n', [E, Nivel, P])
            )
        )
    ).

imprimir_contradicciones(Caso) :-
    writeln('Contradicciones detectadas:'),
    lista_contradicciones(Caso, Lista),
    imprimir_lista(Lista).

imprimir_diagnostico_final(Caso) :-
    diagnostico_mas_probable(Caso, E, P),
    format('Diagnostico mas probable: ~w (puntaje ~w)~n', [E, P]),
    (E == requiere_evaluacion_medica ->
        writeln('No hay evidencia suficiente; se requiere valoracion profesional.')
    ;
        (explicacion_diagnostico(Caso, E, Exp) ->
            format('Explicacion logica: ~w~n', [Exp])
        ;
            true
        )
    ).

imprimir_tratamiento(Caso) :-
    writeln('Tratamiento / seguridad:'),
    (requiere_referencia_medica(Caso, Motivo) ->
        format('  - Referir a un profesional de salud: ~w~n', [Motivo])
    ;
        diagnostico_mas_probable(Caso, E, _),
        (E == requiere_evaluacion_medica ->
            writeln('  - No recomendar medicamento: diagnostico no concluyente.')
        ;
            lista_medicamentos_seguros(Caso, E, Seguros),
            format('  - Medicamentos candidatos seguros en el modelo: ~w~n', [Seguros]),
            lista_medicamentos_descartados(Caso, Descartados),
            format('  - Medicamentos descartados: ~w~n', [Descartados])
        )
    ).

informe_caso(Caso) :-
    paciente(Caso, Paciente, Edad, Peso, Embarazo),
    format('~n==================================================~n', []),
    format('INFORME ROBOTIN-DIAGNOSTICO - ~w~n', [Caso]),
    format('Paciente: ~w | Edad: ~w | Peso: ~w kg | Embarazo: ~w~n',
           [Paciente, Edad, Peso, Embarazo]),
    (motivo_consulta(Caso, Motivo) -> format('Motivo: ~w~n', [Motivo]); true),
    format('==================================================~n', []),
    imprimir_candidatas(Caso),
    nl,
    imprimir_evidencias(Caso),
    nl,
    imprimir_diagnosticos(Caso),
    nl,
    imprimir_contradicciones(Caso),
    nl,
    imprimir_diagnostico_final(Caso),
    nl,
    imprimir_tratamiento(Caso),
    format('==================================================~n', []).

% ----------------------------------------------------------------------------
% 23. CONSULTAS GENERALES SOLICITADAS POR LA APLICACION
% ----------------------------------------------------------------------------

% Consultar sintomas de un caso.
consultar_sintomas(Caso) :-
    forall(hay_sintoma(Caso, S), format('- ~w~n', [S])).

% Consultar antecedentes.
consultar_antecedentes(Caso) :-
    forall(antecedente(Caso, Tipo, Valor),
           format('- ~w: ~w~n', [Tipo, Valor])).

% Consultar enfermedades compatibles.
consultar_compatibles(Caso) :-
    forall(enfermedad_compatible(Caso, E),
           format('- ~w~n', [E])).

% Consultar diagnosticos descartados.
consultar_descartados(Caso) :-
    forall(diagnostico_descartado(Caso, E, R),
           format('- ~w descartado por ~w~n', [E, R])).

% Consultar explicacion de cada candidata.
consultar_explicaciones(Caso) :-
    forall(
        enfermedad_candidata(Caso, E),
        (
            (explicacion_diagnostico(Caso, E, Exp) ->
                format('~w: ~w~n', [E, Exp])
            ;
                format('~w: sin evidencia suficiente~n', [E])
            )
        )
    ).

% Catalogo completo.
mostrar_catalogo :-
    writeln('CATALOGO DE MEDICAMENTOS'),
    forall(
        medicamento(Id, Principio, Indicacion, Grupo),
        format('- ~w | principio activo: ~w | indicacion: ~w | grupo: ~w~n',
               [Id, Principio, Indicacion, Grupo])
    ).

% Muestra las enfermedades y sus evidencias caracteristicas.
mostrar_conocimiento_enfermedad(Enfermedad) :-
    format('ENFERMEDAD: ~w~n', [Enfermedad]),
    findall(S, sintoma_caracteristico(Enfermedad, S), Sintomas),
    format('Sintomas: ~w~n', [Sintomas]),
    findall(S, signo_caracteristico(Enfermedad, S), Signos),
    format('Signos: ~w~n', [Signos]),
    findall(P-R, prueba_caracteristica(Enfermedad, P, R), Pruebas),
    format('Pruebas: ~w~n', [Pruebas]),
    findall(F, criterio_riesgo(Enfermedad, F), Riesgos),
    format('Factores de riesgo: ~w~n', [Riesgos]).
cargar_demo :-
    writeln('Hechos academicos de demostracion disponibles.'),
    writeln('Casos: caso_fiebre, caso_digestivo, caso_respiratorio.').
ayuda :-
    writeln('Consultas: informe_caso(caso_fiebre).'),
    writeln('diagnostico_mas_probable(caso_fiebre, E, Puntaje).'),
    writeln('lista_medicamentos_seguros(caso_fiebre, dengue, Lista).'),
    writeln('lista_contradicciones(caso_fiebre, Lista).'),
    writeln('verificar_interacciones([ibuprofeno, aspirina], Resultado).'),
    writeln('run_tests.').

:- begin_tests(robotin_medicina).
test(casos_demo, [nondet]) :- paciente(caso_fiebre,_,_,_,_), paciente(caso_digestivo,_,_,_,_), paciente(caso_respiratorio,_,_,_,_).
test(dengue_caso_fiebre, [nondet]) :- diagnostico_mas_probable(caso_fiebre,dengue,_).
test(rinitis_respiratorio, [nondet]) :- enfermedad_compatible(caso_respiratorio,rinitis_alergica).
test(ibuprofeno_dengue_bloqueado, [nondet]) :- medicamento_no_seguro(caso_fiebre,ibuprofeno,condicion_del_caso(sospecha_dengue)).
test(interaccion_bidireccional, [nondet]) :- interaccion_detectada(omeprazol,ibuprofeno,requiere_revision_por_gastritis).
:- end_tests(robotin_medicina).

% Convierte las contradicciones en texto para Python.
contradicciones_texto(Caso, Textos) :-
    lista_contradicciones(Caso, Lista),
    maplist(term_string, Lista, Textos).

% Convierte las interacciones en texto para Python.
interacciones_texto(Medicamentos, Textos) :-
    verificar_interacciones(Medicamentos, Resultado),
    maplist(term_string, Resultado, Textos).