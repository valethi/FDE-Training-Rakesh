{{- define "svc.name" -}}{{ .Chart.Name }}{{- end -}}

{{- define "svc.labels" -}}
app.kubernetes.io/name: {{ include "svc.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Values.image.tag | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{- define "svc.selectorLabels" -}}
app.kubernetes.io/name: {{ include "svc.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{/* Immutable image reference: refuses empty or mutable tags (SC-39). */}}
{{- define "svc.image" -}}
{{- $tag := required "image.tag is required: it is set by the promotion PR to a git commit SHA" .Values.image.tag -}}
{{- if or (eq $tag "latest") (not (regexMatch "^[0-9a-f]{7,40}$|^sha256:[0-9a-f]{64}$" $tag)) -}}
{{- fail (printf "image.tag %q must be a git commit SHA or an image digest" $tag) -}}
{{- end -}}
{{- $repo := required "image.repository is required" .Values.image.repository -}}
{{- if hasPrefix "sha256:" $tag -}}{{ $repo }}@{{ $tag }}{{- else -}}{{ $repo }}:{{ $tag }}{{- end -}}
{{- end -}}

{{- define "svc.podSecurityContext" -}}
runAsNonRoot: true
runAsUser: 10001
runAsGroup: 10001
fsGroup: 10001
seccompProfile:
  type: RuntimeDefault
{{- end -}}

{{- define "svc.containerSecurityContext" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
privileged: false
capabilities:
  drop: ["ALL"]
{{- end -}}

{{- define "svc.env" -}}
{{- range $name, $value := .Values.env }}
- name: {{ $name }}
  value: {{ $value | quote }}
{{- end }}
{{- if .Values.secrets.enabled }}
{{- range .Values.secrets.objects }}
- name: {{ .env }}
  valueFrom:
    secretKeyRef:
      name: {{ include "svc.name" $ }}-secrets
      key: {{ .key }}
{{- end }}
{{- end }}
{{- end -}}

{{- define "svc.volumes" -}}
- name: tmp
  emptyDir:
    sizeLimit: {{ .Values.tmpSizeLimit }}
{{- if .Values.secrets.enabled }}
- name: secrets
  csi:
    driver: secrets-store.csi.k8s.io
    readOnly: true
    volumeAttributes:
      secretProviderClass: {{ include "svc.name" . }}
{{- end }}
{{- end -}}

{{- define "svc.volumeMounts" -}}
- name: tmp
  mountPath: /tmp
{{- if .Values.secrets.enabled }}
- name: secrets
  mountPath: /mnt/secrets
  readOnly: true
{{- end }}
{{- end -}}
