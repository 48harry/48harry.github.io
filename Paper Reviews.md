---
layout: page
title: 논문리뷰
subtitle: 화제의 AI 논문을 골라 읽고 정리한 리뷰
permalink: /papers/
full-width: true
---

{%- comment -%} site.tags has no "paper-review" key until the first review is published: sort nil would fail the build {%- endcomment -%}
{%- assign paper_posts = site.tags["paper-review"] -%}

{%- assign shown = site.data.sections["paper-review"].folds | default: 6 -%}

{% if paper_posts and paper_posts.size > shown %}
{%- assign paper_posts = paper_posts | sort: "date" | reverse -%}
<ol class="wide tiles sec-p">
{%- for post in paper_posts offset: shown -%}
{%- include paper-tile.html post=post first=forloop.first -%}
{%- endfor -%}
</ol>
{% endif %}
