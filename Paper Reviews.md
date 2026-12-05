---
layout: page
title: 논문리뷰
subtitle: 아티클 › 새 AI 논문 리뷰
permalink: /papers/
---

{%- assign paper_posts = site.tags["paper-review"] | sort: "date" | reverse -%}

{% if paper_posts.size > 0 %}
<div class="posts-list">
  {% include post-card.html post=paper_posts.first featured=true %}
</div>

<ol class="post-rows">
  {% for post in paper_posts offset: 1 %}
    {% include post-row.html post=post %}
  {% endfor %}
</ol>
{% endif %}
