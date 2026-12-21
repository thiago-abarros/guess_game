{{- define "game.hub" -}}
{{- required "Defina dockerHub em values.yaml após publicar as imagens (k8s/publicar.sh)" .Values.dockerHub -}}
{{- end -}}
