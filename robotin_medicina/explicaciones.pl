% Robotin - modulo Medicina 
:- encoding(utf8).

% Construccion de justificaciones legibles y trazabilidad del razonamiento.
% ----------------------------------------------------------------------------
% 19. EXPLICACION DEL RAZONAMIENTO
% ----------------------------------------------------------------------------

explicacion_diagnostico(Caso, Enfermedad, explicacion(Reglas, Evidencias, Puntaje)) :-
    findall(sintoma(S), (sintoma_caracteristico(Enfermedad, S), hay_sintoma(Caso, S)), RS),
    findall(signo(S), (signo_caracteristico(Enfermedad, S), hay_signo(Caso, S)), RG),
    findall(riesgo(R), (criterio_riesgo(Enfermedad, R), antecedente(Caso, _, R)), RR),
    findall(prueba(P, V), (prueba_caracteristica(Enfermedad, P, V), hay_prueba(Caso, P, V)), RP),
    append([RS, RG, RR, RP], Reglas),
    findall(E, (evidencia(Caso, _, E), (sintoma_caracteristico(Enfermedad, E); signo_caracteristico(Enfermedad, E))), Evidencias),
    puntaje_diagnostico(Caso, Enfermedad, Puntaje).

explicacion_descartes(Caso, Enfermedad, descartado_por(Evidencia)) :-
    diagnostico_descartado(Caso, Enfermedad, Evidencia).
