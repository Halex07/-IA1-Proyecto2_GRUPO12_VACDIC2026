% Robotin - modulo Medicina 

:- encoding(utf8).

% Catalogo de ejemplo y seleccion logica. En Robotin, el catalogo real se
% consultara desde PostgreSQL.
% ----------------------------------------------------------------------------
% 10. CATALOGO DE MEDICAMENTOS (15)
% medicamento(Id, PrincipioActivo, Indicacion, Grupo).
% contraindicacion(Id, Condicion).
% interaccion(Id, MedicamentoConElQueInteractua, Descripcion).
% ----------------------------------------------------------------------------

medicamento(paracetamol, paracetamol, fiebre_y_dolor, analgesico).
medicamento(ibuprofeno, ibuprofeno, dolor_e_inflamacion, aine).
medicamento(aspirina, acido_acetilsalicilico, dolor_y_fiebre, aine).
medicamento(loratadina, loratadina, rinitis_alergica, antihistaminico).
medicamento(cetirizina, cetirizina, rinitis_alergica, antihistaminico).
medicamento(salina_nasal, solucion_salina, congestion_nasal, soporte).
medicamento(omeprazol, omeprazol, acidez_y_gastritis, protector_gastrico).
medicamento(sales_rehidratacion, sales_de_rehidratacion_oral, deshidratacion_leve, rehidratacion).
medicamento(ondansetron, ondansetron, nauseas_y_vomitos, antiemetico).
medicamento(azitromicina, azitromicina, infeccion_bacteriana_seleccionada, antibiotico).
medicamento(amoxicilina, amoxicilina, infeccion_bacteriana_seleccionada, antibiotico).
medicamento(metronidazol, metronidazol, infeccion_por_protozoos_seleccionada, antiparasitario).
medicamento(dextrometorfano, dextrometorfano, tos_seca, antitusivo).
medicamento(ambroxol, ambroxol, tos_con_flema, mucolitico).
medicamento(salbutamol, salbutamol, broncoespasmo, broncodilatador).

% Indicaciones relacionadas con enfermedades.
indicado_para(paracetamol, dengue).
indicado_para(paracetamol, influenza).
indicado_para(paracetamol, covid_19).
indicado_para(paracetamol, faringitis_bacteriana).
indicado_para(paracetamol, gastroenteritis_viral).
indicado_para(paracetamol, intoxicacion_alimentaria).
indicado_para(paracetamol, resfriado_comun).
indicado_para(paracetamol, sinusitis).
indicado_para(paracetamol, bronquitis).
indicado_para(ibuprofeno, influenza).
indicado_para(ibuprofeno, resfriado_comun).
indicado_para(ibuprofeno, sinusitis).
indicado_para(loratadina, rinitis_alergica).
indicado_para(cetirizina, rinitis_alergica).
indicado_para(salina_nasal, resfriado_comun).
indicado_para(salina_nasal, rinitis_alergica).
indicado_para(salina_nasal, sinusitis).
indicado_para(omeprazol, gastritis).
indicado_para(sales_rehidratacion, gastroenteritis_viral).
indicado_para(sales_rehidratacion, intoxicacion_alimentaria).
indicado_para(ondansetron, gastroenteritis_viral).
indicado_para(ondansetron, intoxicacion_alimentaria).
indicado_para(azitromicina, faringitis_bacteriana).
indicado_para(azitromicina, bronquitis).
indicado_para(amoxicilina, faringitis_bacteriana).
indicado_para(amoxicilina, sinusitis).
indicado_para(metronidazol, amebiasis).
indicado_para(dextrometorfano, resfriado_comun).
indicado_para(dextrometorfano, bronquitis).
indicado_para(ambroxol, bronquitis).
indicado_para(salbutamol, bronquitis).


% ----------------------------------------------------------------------------
% 18. RECOMENDACION FARMACOLOGICA
% ----------------------------------------------------------------------------

recomendacion_tratamiento(Caso, referir_a_medico(Motivo)) :-
    requiere_referencia_medica(Caso, Motivo),
    !.

recomendacion_tratamiento(Caso, medicamentos(Enfermedad, Lista)) :-
    diagnostico_mas_probable(Caso, Enfermedad, _),
    Enfermedad \= requiere_evaluacion_medica,
    lista_medicamentos_seguros(Caso, Enfermedad, Lista), Lista \= [].
recomendacion_tratamiento(_, requiere_revision_profesional).

lista_medicamentos_seguros(Caso, Enfermedad, Lista) :-
    findall(M, medicamento_seguro(Caso, Enfermedad, M), L0),
    sort(L0, Lista).

lista_medicamentos_descartados(Caso, Lista) :-
    findall(M-R, medicamento_no_seguro(Caso, M, R), L0),
    sort(L0, Lista).

% Alternativa del mismo diagnostico dentro del catalogo de demostracion.
alternativa_segura(Caso, Enfermedad, Desc, Alternativa) :-
    medicamento_no_seguro(Caso, Desc, _),
    medicamento_seguro(Caso, Enfermedad, Alternativa),
    Alternativa \= Desc.

% Devuelve cada medicamento descartado con todas sus razones, agrupadas.
medicamentos_descartados_detalle(Caso, Lista) :-
    findall(M-R, medicamento_no_seguro(Caso, M, R), L0), sort(L0, Lista).
