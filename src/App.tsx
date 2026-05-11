import { useEffect, useState, type FC } from 'react';
import {
  Alert,
  App as AntdApp,
  Button,
  Card,
  Form,
  Input,
  Layout,
  List,
  Result,
  Space,
  Spin,
  Tabs,
  Tag,
  Typography,
} from 'antd';
import type { CompressRequest, CompressResponse, DemoMeta } from './types';

const { Header, Content } = Layout;
const { Paragraph, Text, Title } = Typography;

const emptyResponse: CompressResponse = {
  normalizedText: '',
  bulletPoints: [],
  parsedJson: null,
  rawOutput: '',
  debugPrompt: '',
};

export const App: FC = () => {
  // 页面基础元信息来自后端，避免前后端双写。
  const [meta, setMeta] = useState<DemoMeta | null>(null);
  // 提交中状态。
  const [loading, setLoading] = useState(false);
  // 当前压缩结果。
  const [result, setResult] = useState<CompressResponse>(emptyResponse);
  // 接口错误消息。
  const [error, setError] = useState('');
  // 用表单承载输入，便于一次性回填样例。
  const [form] = Form.useForm<CompressRequest>();
  const { message } = AntdApp.useApp();

  useEffect(() => {
    const loadMeta = async () => {
      const response = await fetch('/api/meta');
      const nextMeta = (await response.json()) as DemoMeta;

      setMeta(nextMeta);
      form.setFieldsValue({
        dialogue: nextMeta.sampleDialogue,
        previousMemory: nextMeta.samplePreviousMemory,
        upstreamBaseUrl: nextMeta.defaultUpstreamBaseUrl,
        modelNameOverride: nextMeta.defaultUpstreamModel,
      });
    };

    void loadMeta().catch((nextError: unknown) => {
      setError(nextError instanceof Error ? nextError.message : '加载配置失败');
    });
  }, [form]);

  const onFillSample = () => {
    if (!meta) {
      return;
    }

    form.setFieldsValue({
      dialogue: meta.sampleDialogue,
      previousMemory: meta.samplePreviousMemory,
      upstreamBaseUrl: meta.defaultUpstreamBaseUrl,
      modelNameOverride: meta.defaultUpstreamModel,
    });
    void message.success('已回填样例');
  };

  const onSubmit = async (values: CompressRequest) => {
    setLoading(true);
    setError('');

    try {
      const response = await fetch('/api/compress', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(values),
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const nextResult = (await response.json()) as CompressResponse;
      setResult(nextResult);
    } catch (nextError: unknown) {
      setError(nextError instanceof Error ? nextError.message : '压缩失败');
    } finally {
      setLoading(false);
    }
  };

  if (!meta) {
    return (
      <Layout>
        <Content style={{ minHeight: '100vh', display: 'grid', placeItems: 'center' }}>
          <Space direction="vertical" align="center">
            <Spin size="large" />
            <Text>正在加载 demo 配置…</Text>
          </Space>
        </Content>
      </Layout>
    );
  }

  return (
    <AntdApp>
      <Layout>
        <Header style={{ background: '#fff' }}>
          <Space direction="vertical" size={0}>
            <Title level={3} style={{ margin: 0 }}>
              {meta.title}
            </Title>
            <Text type="secondary">{meta.subtitle}</Text>
          </Space>
        </Header>
        <Content style={{ padding: 24 }}>
          <Space direction="vertical" size="large" style={{ width: '100%' }}>
            <Card>
              <Space direction="vertical" style={{ width: '100%' }}>
                <Space wrap>
                  <Tag color="blue">{meta.adapter}</Tag>
                  <Tag>{meta.modelId}</Tag>
                  {meta.requiresUpstream ? <Tag color="gold">需要本地模型服务</Tag> : <Tag color="green">直接本地加载</Tag>}
                </Space>
                {meta.notes.map((note) => (
                  <Alert key={note} message={note} type="info" showIcon />
                ))}
              </Space>
            </Card>

            <Card title="输入">
              <Form form={form} layout="vertical" onFinish={(values) => void onSubmit(values)}>
                <Form.Item
                  label="对话"
                  name="dialogue"
                  rules={[{ required: true, message: '请输入要压缩的对话' }]}
                >
                  <Input.TextArea rows={10} placeholder="粘贴多轮对话" />
                </Form.Item>

                <Form.Item label="既有 memory（可选）" name="previousMemory">
                  <Input.TextArea rows={4} placeholder="适合 session memory 类模型" />
                </Form.Item>

                {meta.requiresUpstream ? (
                  <Form.Item
                    label="上游 Base URL"
                    name="upstreamBaseUrl"
                    rules={[{ required: true, message: '请输入本地模型服务地址' }]}
                  >
                    <Input placeholder="例如 http://127.0.0.1:11434/v1" />
                  </Form.Item>
                ) : null}

                {meta.requiresUpstream ? (
                  <Form.Item
                    label="上游模型名"
                    name="modelNameOverride"
                    rules={[{ required: true, message: '请输入模型名' }]}
                  >
                    <Input placeholder="例如 qwen2.5-3b-memory-summary" />
                  </Form.Item>
                ) : null}

                <Space>
                  <Button onClick={onFillSample}>回填样例</Button>
                  <Button type="primary" htmlType="submit" loading={loading}>
                    开始压缩
                  </Button>
                </Space>
              </Form>
            </Card>

            {error ? <Alert type="error" showIcon message={error} /> : null}

            {result.rawOutput ? (
              <Card title="输出">
                <Tabs
                  items={[
                    {
                      key: 'normalized',
                      label: '规范结果',
                      children: result.normalizedText ? (
                        <Paragraph style={{ marginBottom: 0, whiteSpace: 'pre-wrap' }}>
                          {result.normalizedText}
                        </Paragraph>
                      ) : (
                        <Result status="warning" title="暂无规范化文本" />
                      ),
                    },
                    {
                      key: 'bullets',
                      label: '要点',
                      children: result.bulletPoints.length ? (
                        <List
                          bordered
                          dataSource={result.bulletPoints}
                          renderItem={(item) => <List.Item>{item}</List.Item>}
                        />
                      ) : (
                        <Result status="info" title="模型未返回可拆分要点" />
                      ),
                    },
                    {
                      key: 'json',
                      label: 'JSON',
                      children: result.parsedJson ? (
                        <Input.TextArea value={JSON.stringify(result.parsedJson, null, 2)} rows={16} readOnly />
                      ) : (
                        <Result status="info" title="模型未返回可解析 JSON" />
                      ),
                    },
                    {
                      key: 'raw',
                      label: '原始输出',
                      children: <Input.TextArea value={result.rawOutput} rows={16} readOnly />,
                    },
                    {
                      key: 'prompt',
                      label: '实际 prompt',
                      children: <Input.TextArea value={result.debugPrompt} rows={16} readOnly />,
                    },
                  ]}
                />
              </Card>
            ) : null}
          </Space>
        </Content>
      </Layout>
    </AntdApp>
  );
};
