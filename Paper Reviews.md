---
layout: page
title: 논문리뷰
subtitle: 아티클 › 새 AI 논문 리뷰
permalink: /papers/
---

{%- comment -%} site.tags has no "paper-review" key until the first review is published: sort nil would fail the build {%- endcomment -%}
{%- assign paper_posts = site.tags["paper-review"] -%}

{% if paper_posts and paper_posts.size > 0 %}
{%- assign paper_posts = paper_posts | sort: "date" | reverse -%}
<div class="posts-list">
  {% include post-card.html post=paper_posts.first featured=true %}
</div>

<ol class="post-rows">
  {% for post in paper_posts offset: 1 %}
    {% include post-row.html post=post %}
  {% endfor %}
</ol>
{% endif %}
