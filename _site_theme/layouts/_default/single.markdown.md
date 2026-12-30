{{- $cleanTitle := partial "article_display_title.html" . -}}
{{- $pid := .Params.paper_id | default "" -}}
{{- $cat := .Params.category | default "" -}}
{{- $author := .Params.author | default "Unknown" -}}
{{- $pubDate := .Date -}}
{{- if .Params.original_submitted_date }}{{ $pubDate = time .Params.original_submitted_date }}{{ end -}}
{{- $badgeLabel := index site.Params.badges (.Params.badge | default "text_only") | default "Text Only" -}}
{{- $supportingRepo := partial "paper_supporting_repo.html" . -}}
{{- $revFolder := index hugo.Data.reviews $pid | default dict -}}
{{- $rev := index $revFolder "review" -}}
# {{ $cleanTitle }}

- **Paper ID:** {{ $pid }}
- **Canonical URL:** {{ .Permalink }}
- **Author:** {{ $author }}
- **Category:** {{ $cat }}
- **Published:** {{ $pubDate.Format "2006-01-02" }}
- **Last Updated:** {{ .Date.Format "2006-01-02" }}
- **AI Review Score:** {{ .Params.score | default "?" }}/10 ({{ .Params.verdict | default "ACCEPTED" }})
- **Verification Badge:** {{ $badgeLabel }} ({{ .Params.badge | default "text_only" }})
{{ with $supportingRepo }}- **Supporting Repository:** {{ . }}
{{ end }}{{ with $pid }}- **Review JSON:** https://pubroot.com/reviews/{{ . }}/review.json
{{ end }}
## Abstract

{{ .Params.abstract | default "" | strings.TrimSpace }}

## Article

{{ .RawContent | strings.TrimSpace }}
{{ with $rev }}
## AI Peer Review & Claim Verification
{{ with .review_metadata }}{{ with .reviewer }}
- **Reviewer Model:** {{ . }}
{{ end }}{{ end }}{{ with .summary }}
### Review Summary

{{ . }}
{{ end }}{{ with .confidence }}
{{ $conf := . }}
### Confidence Scores
{{ range $dim := slice "methodology" "factual_accuracy" "novelty" "code_quality" "writing_quality" "reproducibility" }}{{ $val := index $conf $dim }}{{ if ne $val nil }}
- **{{ replace $dim "_" " " }}:** {{ $val }}{{ end }}{{ end }}
{{ end }}{{ with .strengths }}
### Strengths
{{ range . }}
- {{ . }}{{ end }}
{{ end }}{{ with .weaknesses }}
### Weaknesses
{{ range . }}
- {{ . }}{{ end }}
{{ end }}{{ with .claims }}
### Verified Claims
{{ range . }}
- [{{ if .verified }}VERIFIED{{ else }}UNVERIFIED{{ end }}] {{ .text }}{{ with .source }} (Source: {{ . }}){{ end }}{{ end }}
{{ end }}{{ end }}
