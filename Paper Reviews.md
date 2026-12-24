---
layout: page
title: 논문리뷰
subtitle: 화제의 AI 논문을 골라 읽고 정리한 리뷰
permalink: /papers/
full-width: true
---

{%- comment -%} site.tags has no "paper-review" key until the first review is published: sort nil would fail the build {%- endcomment -%}
{%- assign paper_posts = site.tags["paper-review"] -%}

{%- comment -%} 그림 벽은 최신 글부터: 머리의 결에는 이름만 있고, 그림은 여기에만 있다 {%- endcomment -%}
{% if paper_posts %}
{%- assign paper_posts = paper_posts | sort: "date" | reverse -%}
<ol class="wide tiles sec-p">
{%- for post in paper_posts -%}
{%- include paper-tile.html post=post first=forloop.first -%}
{%- endfor -%}
</ol>
{% endif %}
