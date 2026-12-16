/**
 * @file    motor_fixed.h
 * @brief   TI MSPM0G3507 + TB6612FNG 双路直流电机驱动头文件（已对账修复参考版）
 *
 * // G3507 <--> TB6612 引脚映射说明（已由 eda-mcu-bridge 按真实网表自动同步）：
 * //   PA12 <--> PWMA
 * //   PA8  <--> AIN1
 * //   PA9  <--> AIN2
 * //   PB24 <--> STBY
 * //   PB18 <--> BIN1
 * //   PA7  <--> BIN2
 * //   PA13 <--> PWMB
 */

#ifndef __MOTOR_H__
#define __MOTOR_H__

#include <stdint.h>
#include <stdbool.h>
#include <ti/driverlib/dl_gpio.h>

/* ===================== 引脚宏定义区（受 eda-mcu-bridge 门禁保护） ===================== */
#define DC_MOTOR_PWMA_PORT          GPIOA
#define DC_MOTOR_PWMA_PIN           DL_GPIO_PIN_12

#define DC_MOTOR_AIN1_PORT          GPIOA
#define DC_MOTOR_AIN1_PIN           DL_GPIO_PIN_8

#define DC_MOTOR_AIN2_PORT          GPIOA
#define DC_MOTOR_AIN2_PIN           DL_GPIO_PIN_9

#define DC_MOTOR_BIN1_PORT          GPIOB
#define DC_MOTOR_BIN1_PIN           DL_GPIO_PIN_18

#define DC_MOTOR_BIN2_PORT          GPIOA
#define DC_MOTOR_BIN2_PIN           DL_GPIO_PIN_7

#define DC_MOTOR_PWMB_PORT          GPIOA
#define DC_MOTOR_PWMB_PIN           DL_GPIO_PIN_13

#define DC_MOTOR_STBY_PORT          GPIOB
#define DC_MOTOR_STBY_PIN           DL_GPIO_PIN_24
/* ===================== 引脚宏定义区结束 ===================== */

typedef enum {
    MOTOR_CH_A = 0,
    MOTOR_CH_B = 1
} motor_channel_t;

typedef enum {
    MOTOR_DIR_STOP = 0,
    MOTOR_DIR_FWD  = 1,
    MOTOR_DIR_REV  = 2,
    MOTOR_DIR_BRAKE = 3
} motor_dir_t;

/**
 * @brief 初始化 MSPM0G3507 电机 PWM 定时器与 TB6612 控制 GPIO
 */
void motor_init(void);

/**
 * @brief 设置指定通道电机 PWM 占空比（0 ~ 1000 对应 0.0% ~ 100.0%）
 */
void motor_set_duty(motor_channel_t ch, uint16_t duty_permille);

/**
 * @brief 设置指定通道电机转向（正转/反转/停止/刹车）
 */
void motor_set_direction(motor_channel_t ch, motor_dir_t dir);

#endif /* __MOTOR_H__ */
