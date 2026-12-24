---
layout: page
title: 소개
description: "Geunyeong Cho 소개: 아주대학교 산업공학·인공지능융합 전공, 데이터·ML·자동화 분야의 학력, 기술 스택, 자격증"
full-width: true
# 머리에 크게 나오는 것 (_includes/about-poster.html)
profile:
  name: Geunyeong Cho
  photo: /assets/img/personal_image.jpg
  role: Industrial Engineering & Applied AI @ Ajou University
  focus: AI, Optimization, ML, Data, Automation
  links:
    - { name: GitHub, icon: "github", url: "https://github.com/48harry" }
    - { name: LinkedIn, icon: "linkedin-in", url: "https://www.linkedin.com/in/geunyeong-cho-929a6239a" }
    - { name: Kaggle, icon: "kaggle", url: "https://www.kaggle.com/48harry" }
    - { name: YouTube, icon: "youtube", url: "https://www.youtube.com/@Geunyeong_Cho" }
    - { name: 네이버 블로그, icon: "n", url: "https://blog.naver.com/48harry" }
    - { name: 이메일, icon: "envelope", url: "mailto:a01062064071@gmail.com" }
# 머리의 결: 한 겹이 아래 섹션 하나의 요약이다. 아래 내용을 바꾸면 여기도 맞춘다 (note는 올렸을 때 보이는 둘째 줄)
folds:
  - { to: education, kind: a, name: Education, title: Ajou University, note: "B.S. Industrial Engineering & Applied Artificial Intelligence" }
  - { to: languages, kind: n, name: Languages, title: "Korean, English, Japanese", note: "TOEIC 915, OPIc" }
  - { to: tech-stack, kind: p, name: Tech Stack, title: "Python, SQL, ML, LLM Apps", note: "PyTorch, scikit-learn, LangChain, LangGraph, FastAPI, Docker, n8n, AWS EC2" }
  - { to: certifications, kind: b, name: Certifications, title: "SQLD, 빅데이터 분석기사, 정보처리기사, Google AI", note: "Korea Data Agency, HRD Korea, Google" }
---

<div class="wide about">

  {%- include about-projects.html -%}
  {%- if project_posts.size > 0 %}
  <section class="about-section sec-b" id="projects">
    <h2 class="section-title">Projects</h2>
    <div class="about-sheet">
      <ul class="project-list">
        {%- for p in project_posts %}
        <li>
          <a href="{{ p.url | relative_url }}">
            <span class="project-name">{{ project_names[forloop.index0] }}</span>
            <span class="project-story">{{ p.title | strip_html }}</span>
            <time datetime="{{ p.date | date_to_xmlschema }}">{{ p.date | date: "%Y.%m" }}</time>
          </a>
        </li>
        {%- endfor %}
      </ul>
    </div>
  </section>
  {%- endif %}

  <section class="about-section sec-a" id="education">
    <h2 class="section-title">Education</h2>
    <div class="about-sheet">
      <div class="edu">
        <p class="edu-school">Ajou University <span class="edu-ko">아주대학교</span></p>
        <p class="edu-major">B.S. Industrial Engineering &amp; Applied Artificial Intelligence</p>
        <p class="edu-major-ko">산업공학 / 인공지능융합 전공</p>
        <p class="edu-gpa">GPA <strong>3.74</strong> / 4.5</p>
      </div>
    </div>
  </section>

  <section class="about-section sec-n" id="languages">
    <h2 class="section-title">Languages</h2>
    <div class="about-sheet">
      <ul class="lang-list">
        <li>
          <div class="lang-head"><span>Korean</span><span class="lang-level">Native</span></div>
        </li>
        <li>
          <div class="lang-head"><span>English</span><span class="lang-level">Fluent (TOEIC 915, OPIc)</span></div>
        </li>
        <li>
          <div class="lang-head"><span>Japanese</span><span class="lang-level">Intermediate</span></div>
        </li>
      </ul>
    </div>
  </section>

  <section class="about-section sec-p" id="tech-stack">
    <h2 class="section-title">Tech Stack</h2>
    <div class="about-sheet">
      <ul class="stack-list">
        <li>Python</li>
        <li>C / C#</li>
        <li>SQL <small>MySQL</small></li>
        <li>ML, DL <small>PyTorch, scikit-learn</small></li>
        <li>LLM Apps <small>LangChain, LangGraph</small></li>
        <li>Vector DB <small>ChromaDB, FAISS</small></li>
        <li>Backend <small>FastAPI</small></li>
        <li>Automation <small>Docker, n8n</small></li>
        <li>Cloud <small>AWS EC2</small></li>
        <li>Git <small>GitHub</small></li>
      </ul>
    </div>
  </section>

  <section class="about-section sec-b" id="certifications">
    <h2 class="section-title">Certifications</h2>
    <div class="about-sheet">
      <ul class="cert-list">
        <li><span class="cert-name">SQLD (SQL Developer)</span><span class="cert-org">Korea Data Agency</span><span class="year-badge">2026</span></li>
        <li><span class="cert-name">빅데이터 분석기사 <small>Bigdata Analysis Engineer</small></span><span class="cert-org">Korea Data Agency</span><span class="year-badge">2026</span></li>
        <li><span class="cert-name">정보처리기사 <small>Engineer Information Processing</small></span><span class="cert-org">HRD Korea</span><span class="year-badge">2026</span></li>
        <li><span class="cert-name">Google AI Professional Certificate</span><span class="cert-org">Google</span><span class="year-badge">2026</span></li>
      </ul>
    </div>
  </section>

  <!-- My story: 내용을 채우면 아래 주석을 풀어 주세요
  <section class="about-section sec-a">
    <h2 class="section-title">My Story</h2>
    <div class="about-sheet"><p></p></div>
  </section>
  -->

</div>
