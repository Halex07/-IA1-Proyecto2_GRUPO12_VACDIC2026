% Robotin - modulo Medicina 

:- encoding(utf8).

% Seguridad del prototipo: signos de alarma, alergias y contraindicaciones.
signo_alarma(dolor_abdominal_intenso).
signo_alarma(vomitos_persistentes).
signo_alarma(sangrado).
signo_alarma(dificultad_respiratoria).
signo_alarma(confusion).
signo_alarma(desmayo).
signo_alarma(deshidratacion_severa).
signo_alarma(dolor_toracico).

% Contraindicaciones y precauciones modeladas para el ejercicio.
contraindicacion(ibuprofeno, sospecha_dengue).
contraindicacion(ibuprofeno, gastritis_cronica).
contraindicacion(aspirina, sospecha_dengue).
contraindicacion(aspirina, menor_de_edad).
contraindicacion(amoxicilina, alergia_penicilina).
contraindicacion(azitromicina, interaccion_con_medicamento_actual).
contraindicacion(metronidazol, embarazo_sin_valoracion).
contraindicacion(ondansetron, interaccion_con_medicamento_actual).
contraindicacion(dextrometorfano, interaccion_con_medicamento_actual).


% ----------------------------------------------------------------------------
% 16. SIGNOS DE ALARMA Y REFERENCIA MEDICA
% ----------------------------------------------------------------------------

hay_signo_alarma(Caso, Signo) :-
    hay_evidencia(Caso, Signo),
    signo_alarma(Signo).

requiere_referencia_medica(Caso, Motivo) :-
    hay_signo_alarma(Caso, Motivo),
    !.

requiere_referencia_medica(Caso, sospecha_dengue_con_plaquetas_bajas) :-
    enfermedad_candidata(Caso, dengue),
    hay_evidencia(Caso, prueba_dengue_positiva),
    hay_evidencia(Caso, plaquetas_disminuidas),
    !.

requiere_referencia_medica(Caso, enfermedad_cronica_relevante) :-
    paciente(Caso, Paciente, _, _, _),
    enfermedad_cronica(Paciente, asma),
    hay_evidencia(Caso, sibilancias_leves),
    !.

% ----------------------------------------------------------------------------
% 17. SEGURIDAD FARMACOLOGICA
% ----------------------------------------------------------------------------

% Identifica al paciente asociado con el caso.
paciente_de_caso(Caso, Paciente) :-
    paciente(Caso, Paciente, _, _, _).

% Condiciones personales que pueden impedir o limitar un medicamento.
condicion_paciente(Paciente, alergia_penicilina) :-
    alergia(Paciente, penicilina).
condicion_paciente(Paciente, gastritis_cronica) :-
    enfermedad_cronica(Paciente, gastritis_cronica).
condicion_paciente(Paciente, menor_de_edad) :-
    dato_edad(Paciente, Edad),
    Edad < 18.
condicion_paciente(Paciente, embarazo_sin_valoracion) :-
    paciente(_, Paciente, _, _, si).

dato_edad(Paciente, Edad) :-
    paciente(_, Paciente, Edad, _, _).

% Sospecha de dengue impide sugerir AINE en este ejemplo.
condicion_del_caso(Caso, sospecha_dengue) :-
    enfermedad_candidata(Caso, dengue),
    (compatible_por_signo(Caso, dengue); compatible_por_riesgo(Caso, dengue); compatible_por_prueba(Caso, dengue)),
    !.

% Busca interacciones con medicamentos actuales.
interaccion_con_actual(Paciente, Medicamento, Actual, Descripcion) :-
    medicamento_actual(Paciente, Actual),
    Actual \= ninguno,
    interaccion_detectada(Medicamento, Actual, Descripcion).

% Devuelve todas las razones aplicables (sin cortes que oculten otras causas).
medicamento_no_seguro(Caso, Medicamento, alergia(Al)) :-
    paciente_de_caso(Caso, Paciente), alergia(Paciente, Al), Al \= ninguna,
    medicamento(Medicamento, Principio, _, _), principio_alergeno(Principio, Al).
medicamento_no_seguro(Caso, Medicamento, condicion(Condicion)) :-
    paciente_de_caso(Caso, Paciente), contraindicacion(Medicamento, Condicion),
    condicion_paciente(Paciente, Condicion).
medicamento_no_seguro(Caso, Medicamento, condicion_del_caso(Condicion)) :-
    contraindicacion(Medicamento, Condicion), condicion_del_caso(Caso, Condicion).
medicamento_no_seguro(Caso, Medicamento, interaccion(Actual, Descripcion)) :-
    paciente_de_caso(Caso, Paciente), interaccion_con_actual(Paciente, Medicamento, Actual, Descripcion).

% Relacion simplificada entre principio activo y alergia.
principio_alergeno(amoxicilina, penicilina).
principio_alergeno(azitromicina, macrolidos).

% Un medicamento se considera candidato seguro solo si no hay razon de descarte.
medicamento_seguro(Caso, Enfermedad, Medicamento) :-
    indicado_para(Medicamento, Enfermedad),
    medicamento(Medicamento, _, _, _),
    \+ medicamento_no_seguro(Caso, Medicamento, _),
    \+ requiere_referencia_medica(Caso, _).

