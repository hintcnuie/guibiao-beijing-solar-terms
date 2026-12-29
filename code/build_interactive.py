#!/usr/bin/env python3
"""把 Three.js r128 内联进模板，生成单文件离线互动网页。

对应会话中使用的构建命令：
    out = template.replace('/*__THREE_INLINE__*/', three_js)
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, 'code', 'interactive_template.html')
THREE = os.path.join(ROOT, 'vendor', 'three.r128.min.js')
OUT = os.path.join(ROOT, 'deliverables', '圭表与二十四节气-ThreeJS互动演示.html')


def main():
    tpl = open(TPL, encoding='utf-8').read()
    three = open(THREE, encoding='utf-8').read()
    assert '/*__THREE_INLINE__*/' in tpl, '模板中缺少 Three.js 占位符'
    out = tpl.replace('/*__THREE_INLINE__*/', three)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(out)
    print('wrote', OUT, len(out), 'chars')


if __name__ == '__main__':
    main()
