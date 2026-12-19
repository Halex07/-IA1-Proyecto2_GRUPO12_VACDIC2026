% Robotin - modulo Medicina 

:- encoding(utf8).

% La consulta la puse bidireccional: A-B equivale a B-A.
interaccion(ibuprofeno, omeprazol, requiere_revision_por_gastritis).
interaccion(aspirina, ibuprofeno, aumenta_riesgo_efectos_adversos).
interaccion(azitromicina, salbutamol, requiere_revision_de_riesgo_cardiaco).
interaccion(ondansetron, salbutamol, requiere_revision_profesional).
interaccion(dextrometorfano, medicamento_sedante, puede_aumentar_sedacion).

interaccion_detectada(A, B, Descripcion) :- interaccion(A, B, Descripcion).
interaccion_detectada(A, B, Descripcion) :- interaccion(B, A, Descripcion).

par_interactuante(A, B, Descripcion) :-
    interaccion_detectada(A, B, Descripcion), A @< B.

verificar_interacciones(Lista, Resultado) :-
    findall(interaccion(A,B,Descripcion),
        (select(A, Lista, Resto), member(B, Resto), interaccion_detectada(A,B,Descripcion)),
        R0), sort(R0, Resultado).
