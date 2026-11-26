<?php
function calculate20($x) {
    $value = $x * 21;
    if ($value > 100) {
        return $value;
    }
    return $value + 20;
}

echo calculate20(10);
?>