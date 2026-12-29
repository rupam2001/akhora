import type { ReactNode } from 'react';
import * as Button from '@/components/ui/button';
import * as Modal from '@/components/ui/modal';

type Props = { trigger: ReactNode; title: string; text: string; action: string; onConfirm: () => void };

export function Confirm({ trigger, title, text, action, onConfirm }: Props) {
  return (
    <Modal.Root>
      <Modal.Trigger asChild>{trigger}</Modal.Trigger>
      <Modal.Content showClose={false}>
        <Modal.Body>
          <Modal.Title className='text-label-md'>{title}</Modal.Title>
          <Modal.Description className='mt-2 text-paragraph-sm'>{text}</Modal.Description>
        </Modal.Body>
        <Modal.Footer className='justify-end'>
          <Modal.Close asChild>
            <Button.Root variant='neutral' mode='stroke' size='small'>
              Cancel
            </Button.Root>
          </Modal.Close>
          <Modal.Close asChild>
            <Button.Root variant='error' size='small' onClick={onConfirm}>
              {action}
            </Button.Root>
          </Modal.Close>
        </Modal.Footer>
      </Modal.Content>
    </Modal.Root>
  );
}
