% Robotin - modulo Medicina 

:- encoding(utf8).

% ----------------------------------------------------------------------------
% 11. RELACION ENTRE DECLARACIONES Y EVIDENCIAS
% declaracion_evidencia(Afirmacion, Evidencia, ValorQueCoincide).
% ----------------------------------------------------------------------------

declaracion_evidencia(tiene_fiebre, fiebre, si).
declaracion_evidencia(tiene_fiebre, ausencia_de_fiebre, no).
declaracion_evidencia(tiene_erupcion, erupcion_cutanea, si).
declaracion_evidencia(presenta_dolor_muscular, dolor_muscular, si).
declaracion_evidencia(tiene_dolor_retroocular, dolor_retroocular, si).
declaracion_evidencia(tiene_diarrea, diarrea, si).
declaracion_evidencia(tiene_vomitos, vomitos, si).
declaracion_evidencia(tiene_dolor_abdominal, dolor_abdominal, si).
declaracion_evidencia(comio_en_la_calle, comida_callejera, si).
declaracion_evidencia(consume_alimentos_mal_conservados, alimento_mal_conservado, si).
declaracion_evidencia(tiene_tos, tos_seca, si).
declaracion_evidencia(tiene_congestion, congestion_nasal, si).
declaracion_evidencia(presenta_estornudos, estornudos, si).
declaracion_evidencia(tiene_alergia_al_polvo, polvo, si).

% ----------------------------------------------------------------------------
% 12. PREDICADOS AUXILIARES Y CONSULTAS DE EVIDENCIA
% ----------------------------------------------------------------------------

hay_evidencia(Caso, E) :-
    evidencia(Caso, _, E).

hay_sintoma(Caso, S) :-
    evidencia(Caso, sintoma, S).

hay_signo(Caso, S) :-
    evidencia(Caso, signo, S).

hay_prueba(Caso, P, R) :-
    resultado_prueba(Caso, P, R, _).

hay_antecedente(Caso, V) :-
    antecedente(Caso, _, V).

% Recursividad sobre listas: verifica si todos los elementos estan presentes.
todos_presentes(_, []).
todos_presentes(Caso, [H|T]) :-
    hay_evidencia(Caso, H),
    todos_presentes(Caso, T).

% Recursividad sobre listas: cuenta coincidencias.
contar_coincidencias(_, [], 0).
contar_coincidencias(Caso, [H|T], Total) :-
    contar_coincidencias(Caso, T, Parcial),
    ( hay_evidencia(Caso, H) ->
        Total is Parcial + 1
    ;
        Total = Parcial
    ).

% Obtiene todas las evidencias de un caso.
lista_evidencias(Caso, Lista) :-
    findall(E, evidencia(Caso, _, E), L0),
    sort(L0, Lista).

% Obtiene todas las enfermedades candidatas de un caso.
lista_candidatas(Caso, Lista) :-
    findall(E, enfermedad_candidata(Caso, E), L0),
    sort(L0, Lista).

% ----------------------------------------------------------------------------
% 13. REGLAS DE COMPATIBILIDAD Y CRITERIOS
% ----------------------------------------------------------------------------

% Una enfermedad es compatible si presenta al menos un sintoma caracteristico.
enfermedad_compatible(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    sintoma_caracteristico(Enfermedad, Sintoma),
    hay_sintoma(Caso, Sintoma).

% Compatibilidad por signo.
compatible_por_signo(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    signo_caracteristico(Enfermedad, Signo),
    hay_signo(Caso, Signo).

% Compatibilidad por factor de riesgo.
compatible_por_riesgo(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    criterio_riesgo(Enfermedad, Riesgo),
    antecedente(Caso, _, Riesgo).

% Compatibilidad por resultado de prueba.
compatible_por_prueba(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    prueba_caracteristica(Enfermedad, Prueba, Resultado),
    hay_prueba(Caso, Prueba, Resultado).

% Criterios minimos: al menos dos sintomas o una prueba positiva especifica.
cumple_criterio_minimo(Caso, Enfermedad) :-
    findall(S, (sintoma_caracteristico(Enfermedad, S), hay_sintoma(Caso, S)), Sintomas),
    length(Sintomas, N),
    N >= 2,
    !.
cumple_criterio_minimo(Caso, Enfermedad) :-
    compatible_por_prueba(Caso, Enfermedad).

% Una enfermedad se descarta si hay una evidencia de exclusion asociada.
diagnostico_descartado(Caso, Enfermedad, Evidencia) :-
    enfermedad_candidata(Caso, Enfermedad),
    criterio_exclusion(Enfermedad, Evidencia),
    hay_evidencia(Caso, Evidencia).

% Enfermedad no descartada: no se encuentra evidencia de exclusion.
diagnostico_no_descartado(Caso, Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    \+ diagnostico_descartado(Caso, Enfermedad, _).

% Candidata que cumple criterios y no esta descartada.
diagnostico_elegible(Caso, Enfermedad) :-
    cumple_criterio_minimo(Caso, Enfermedad),
    diagnostico_no_descartado(Caso, Enfermedad).

% ----------------------------------------------------------------------------
% 14. PUNTUACION Y NIVEL DE PROBABILIDAD 
% ----------------------------------------------------------------------------

% Cada sintoma caracteristico suma 2 puntos.
puntos_sintomas(Caso, Enfermedad, Puntos) :-
    findall(S, (sintoma_caracteristico(Enfermedad, S), hay_sintoma(Caso, S)), Lista),
    length(Lista, N),
    Puntos is N * 2.

% Cada signo caracteristico suma 2 puntos.
puntos_signos(Caso, Enfermedad, Puntos) :-
    findall(S, (signo_caracteristico(Enfermedad, S), hay_signo(Caso, S)), Lista),
    length(Lista, N),
    Puntos is N * 2.

% Cada factor de riesgo suma 1 punto.
puntos_riesgos(Caso, Enfermedad, Puntos) :-
    findall(R, (criterio_riesgo(Enfermedad, R), antecedente(Caso, _, R)), Lista),
    length(Lista, N),
    Puntos is N.

% Una prueba positiva especifica suma 5 puntos.
puntos_pruebas(Caso, Enfermedad, 5) :-
    compatible_por_prueba(Caso, Enfermedad),
    !.
puntos_pruebas(_, _, 0).

% Una exclusion resta 100 puntos y provoca descarte.
puntos_exclusion(Caso, Enfermedad, -100) :-
    diagnostico_descartado(Caso, Enfermedad, _),
    !.
puntos_exclusion(_, _, 0).

puntaje_diagnostico(Caso, Enfermedad, Total) :-
    puntos_sintomas(Caso, Enfermedad, PS),
    puntos_signos(Caso, Enfermedad, PG),
    puntos_riesgos(Caso, Enfermedad, PR),
    puntos_pruebas(Caso, Enfermedad, PP),
    puntos_exclusion(Caso, Enfermedad, PE),
    Total is PS + PG + PR + PP + PE.

nivel_probabilidad(Caso, Enfermedad, descartado) :-
    diagnostico_descartado(Caso, Enfermedad, _),
    !.
nivel_probabilidad(Caso, Enfermedad, alto) :-
    puntaje_diagnostico(Caso, Enfermedad, P),
    P >= 9,
    !.
nivel_probabilidad(Caso, Enfermedad, medio) :-
    puntaje_diagnostico(Caso, Enfermedad, P),
    P >= 4,
    !.
nivel_probabilidad(Caso, Enfermedad, bajo) :-
    puntaje_diagnostico(Caso, Enfermedad, _).

% Devuelve resultados ordenables como pares Puntaje-Enfermedad.
puntaje_par(Caso, Puntaje-Enfermedad) :-
    enfermedad_candidata(Caso, Enfermedad),
    puntaje_diagnostico(Caso, Enfermedad, Puntaje),
    diagnostico_elegible(Caso, Enfermedad).

% Selecciona el diagnostico con mayor puntuacion.
diagnostico_mas_probable(Caso, Enfermedad, Puntaje) :-
    findall(P-E, puntaje_par(Caso, P-E), Pares),
    Pares \= [],
    keysort(Pares, Ordenados),
    last(Ordenados, Puntaje-Enfermedad),
    !.

% Si no existe diagnostico elegible, se solicita evaluacion profesional.
diagnostico_mas_probable(Caso, requiere_evaluacion_medica, 0) :-
    \+ (puntaje_par(Caso, _, _)).

% ----------------------------------------------------------------------------
% 15. DETECCION DE CONTRADICCIONES
% ----------------------------------------------------------------------------

% Contradiccion entre dos declaraciones sobre la misma afirmacion.
contradiccion_declaraciones(Caso, Afirmacion, Fuente1, Valor1, Fuente2, Valor2) :-
    declaracion(Caso, Fuente1, Afirmacion, Valor1),
    declaracion(Caso, Fuente2, Afirmacion, Valor2),
    Fuente1 @< Fuente2,
    Valor1 \= Valor2.

% Contradiccion entre declaracion y evidencia clinica.
contradiccion_evidencia_declaracion(Caso, Fuente, Afirmacion, Valor, Evidencia) :-
    declaracion(Caso, Fuente, Afirmacion, Valor),
    declaracion_evidencia(Afirmacion, Evidencia, ValorEsperado),
    Valor \= ValorEsperado,
    hay_evidencia(Caso, Evidencia).

% Lista de contradicciones encontradas.
lista_contradicciones(Caso, Lista) :-
    findall(
        contradiccion_declaracion(A, F1, V1, F2, V2),
        contradiccion_declaraciones(Caso, A, F1, V1, F2, V2),
        L1
    ),
    findall(
        contradiccion_evidencia(F, A, V, E),
        contradiccion_evidencia_declaracion(Caso, F, A, V, E),
        L2
    ),
    append(L1, L2, L),
    sort(L, Lista).
